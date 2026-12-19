package com.riskfix.service;

import com.riskfix.client.AiMemoryClient;
import com.riskfix.dto.DocumentDto;
import com.riskfix.dto.UploadResponseDto;
import com.riskfix.dto.ai.*;
import com.riskfix.entity.*;
import com.riskfix.repository.ControlRepository;
import com.riskfix.repository.DocumentRepository;
import com.riskfix.repository.EvidenceRepository;
import com.riskfix.repository.FindingRepository;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.multipart.MultipartFile;

import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import java.util.Optional;

@Service
public class DocumentService {

    private static final Logger log = LoggerFactory.getLogger(DocumentService.class);

    private final DocumentRepository documentRepository;
    private final FindingRepository findingRepository;
    private final ControlRepository controlRepository;
    private final EvidenceRepository evidenceRepository;
    private final TextExtractionService textExtractionService;
    private final AiMemoryClient aiMemoryClient;

    public DocumentService(DocumentRepository documentRepository,
                           FindingRepository findingRepository,
                           ControlRepository controlRepository,
                           EvidenceRepository evidenceRepository,
                           TextExtractionService textExtractionService,
                           AiMemoryClient aiMemoryClient) {
        this.documentRepository = documentRepository;
        this.findingRepository = findingRepository;
        this.controlRepository = controlRepository;
        this.evidenceRepository = evidenceRepository;
        this.textExtractionService = textExtractionService;
        this.aiMemoryClient = aiMemoryClient;
    }

    public List<DocumentDto> getAllDocuments() {
        return documentRepository.findAllByOrderByUploadedAtDesc().stream()
                .map(this::toDto)
                .toList();
    }

    @Transactional
    public UploadResponseDto uploadDocument(MultipartFile file) {
        String filename = file.getOriginalFilename() != null ? file.getOriginalFilename() : "unknown";

        // 1. Validate and extract text + page count in a single parse — may throw, let propagate
        TextExtractionService.ExtractionResult extraction = textExtractionService.extractTextAndPageCount(file);
        String text = extraction.text();
        int pageCount = extraction.pageCount();

        // 2. Save document with UPLOADED status
        Document doc = documentRepository.save(Document.builder()
                .filename(filename)
                .uploadedAt(Instant.now())
                .status(DocumentStatus.UPLOADED)
                .pageCount(pageCount > 0 ? pageCount : null)
                .demoData(false)
                .build());

        // 3. Set to PROCESSING
        doc.setStatus(DocumentStatus.PROCESSING);
        documentRepository.save(doc);

        // 4. Call AI extract
        AiExtractRequest extractReq = new AiExtractRequest(doc.getId(), filename, text);
        Optional<AiExtractResponse> aiExtractOpt = aiMemoryClient.extract(extractReq);

        if (aiExtractOpt.isEmpty()) {
            log.warn("AI service unavailable during extract for document {}. Saving with UPLOADED status.", doc.getId());
            doc.setStatus(DocumentStatus.UPLOADED);
            documentRepository.save(doc);
            return new UploadResponseDto(doc.getId(), filename, "UPLOADED", 0);
        }

        AiExtractResponse aiExtract = aiExtractOpt.get();

        // 5. Upsert findings — insert new, update severity/status when code already exists
        List<Finding> processedFindings = new ArrayList<>();
        List<ExtractedFinding> validFindings = new ArrayList<>();
        if (aiExtract.getFindings() != null) {
            for (ExtractedFinding ef : aiExtract.getFindings()) {
                if (!isValidExtractedFinding(ef)) {
                    log.warn("Dropping invalid AI-extracted finding: {}", ef);
                    continue;
                }
                Optional<Finding> existing = findingRepository.findByCode(ef.getCode());
                Finding f;
                if (existing.isPresent()) {
                    f = existing.get();
                    // Only apply status/severity/year from a document if it is not older
                    // than what is already recorded. A remediation report uploaded after
                    // an audit must not roll the finding back to OPEN/2024.
                    boolean incomingIsOlder = ef.getAuditYear() != null
                            && f.getAuditYear() != null
                            && ef.getAuditYear() < f.getAuditYear();
                    if (incomingIsOlder) {
                        // An older document must not roll back status, year, or sourceDocument.
                        // Exception: if the existing finding has no severity yet (a remediation
                        // report arrived before the audit), the older audit document may fill it.
                        if (f.getSeverity() == null && ef.getSeverity() != null) {
                            f.setSeverity(FindingSeverity.valueOf(ef.getSeverity()));
                            log.info("Finding {} older document fills previously null severity: {}",
                                    ef.getCode(), ef.getSeverity());
                        }
                        log.info("Finding {} older document ({}) preserved; recorded year {}; status/year/sourceDocument unchanged",
                                ef.getCode(), ef.getAuditYear(), f.getAuditYear());
                    } else {
                        // Only overwrite what THIS document actually states. A remediation
                        // report gives status but no severity, so a null severity must keep
                        // the severity the original audit established, not wipe it.
                        if (ef.getSeverity() != null) f.setSeverity(FindingSeverity.valueOf(ef.getSeverity()));
                        if (ef.getStatus() != null) f.setStatus(FindingStatus.valueOf(ef.getStatus()));
                        if (ef.getAuditYear() != null) f.setAuditYear(ef.getAuditYear());
                        f.setSourceDocument(doc);
                    }
                    if (ef.getDescription() != null) f.setDescription(ef.getDescription());
                    if (ef.getControlCode() != null) f.setControlCode(ef.getControlCode());
                    f = findingRepository.save(f);
                    log.info("Updated finding {}", ef.getCode());
                } else {
                    // A new finding needs at least a status; severity is nullable so a
                    // remediation-first upload can land the finding with null severity.
                    if (ef.getStatus() == null) {
                        log.warn("Skipping new finding {} \u2014 document states no status, "
                                + "and no earlier audit recorded this code", ef.getCode());
                        continue;
                    }
                    FindingSeverity severity = ef.getSeverity() != null
                            ? FindingSeverity.valueOf(ef.getSeverity()) : null;
                    // title is NOT NULL in the DB; fall back to description or code
                    // when the AI returns null (common for remediation/evidence docs)
                    String effectiveTitle = effectiveTitle(ef);
                    f = findingRepository.save(Finding.builder()
                            .code(ef.getCode())
                            .title(effectiveTitle)
                            .description(ef.getDescription())
                            .severity(severity)
                            .status(FindingStatus.valueOf(ef.getStatus()))
                            .auditYear(ef.getAuditYear())
                            .controlCode(ef.getControlCode())
                            .sourceDocument(doc)
                            .demoData(false)
                            .build());
                    log.info("Inserted finding {}", ef.getCode());
                }
                processedFindings.add(f);
                validFindings.add(ef);
            }
        }

        // 6. Persist valid controls (upsert by code)
        List<ExtractedControl> validControls = new ArrayList<>();
        if (aiExtract.getControls() != null) {
            for (ExtractedControl ec : aiExtract.getControls()) {
                if (ec.getCode() == null || ec.getCode().isBlank()) continue;
                if (ec.getName() == null || ec.getName().isBlank()) {
                    log.warn("Dropping control {} — missing name", ec.getCode());
                    continue;
                }
                if (controlRepository.findByCode(ec.getCode()).isPresent()) continue;
                try {
                    controlRepository.save(Control.builder()
                            .code(ec.getCode())
                            .name(ec.getName())
                            .status(ec.getStatus() != null ? ControlStatus.valueOf(ec.getStatus()) : ControlStatus.ACTIVE)
                            .evidenceStatus(ec.getEvidenceStatus() != null
                                    ? EvidenceStatus.valueOf(ec.getEvidenceStatus()) : EvidenceStatus.MISSING)
                            .demoData(false)
                            .build());
                    validControls.add(ec);
                } catch (IllegalArgumentException e) {
                    log.warn("Dropping control {} — invalid enum: {}", ec.getCode(), e.getMessage());
                }
            }
        }

        // 7. Persist evidence — map evidenceStatus correctly
        List<ExtractedEvidence> validEvidence = new ArrayList<>();
        if (aiExtract.getEvidence() != null) {
            for (ExtractedEvidence ee : aiExtract.getEvidence()) {
                if (ee.getEvidenceStatus() == null) {
                    log.warn("Dropping evidence for {} — missing evidenceStatus", ee.getFindingCode());
                    continue;
                }
                try {
                    evidenceRepository.save(Evidence.builder()
                            .description(ee.getDescription())
                            .findingCode(ee.getFindingCode())
                            .controlCode(ee.getControlCode())
                            .observedAt(ee.getObservedAt())
                            .status(EvidenceStatus.valueOf(ee.getEvidenceStatus()))
                            .demoData(false)
                            .build());
                    validEvidence.add(ee);
                } catch (IllegalArgumentException e) {
                    log.warn("Dropping evidence — invalid evidenceStatus: {}", e.getMessage());
                }
            }
        }

        // 8. Call AI retain
        AiRetainRequest retainReq = new AiRetainRequest(doc.getId(), filename,
                validFindings, validControls, validEvidence);
        Optional<AiRetainResponse> retainOpt = aiMemoryClient.retain(retainReq);
        if (retainOpt.isEmpty()) {
            log.warn("AI retain failed for document {} — memories not written, proceeding without memory", doc.getId());
        } else {
            log.info("AI retained {} memories for document {}", retainOpt.get().getMemoriesWritten(), doc.getId());
        }

        // 9. Mark PROCESSED
        doc.setStatus(DocumentStatus.PROCESSED);
        documentRepository.save(doc);

        return new UploadResponseDto(doc.getId(), filename, "PROCESSED", processedFindings.size());
    }

    private static String effectiveTitle(ExtractedFinding ef) {
        if (ef.getTitle() != null && !ef.getTitle().isBlank()) return ef.getTitle();
        if (ef.getDescription() != null && !ef.getDescription().isBlank()) {
            String desc = ef.getDescription().strip();
            return desc.length() > 120 ? desc.substring(0, 120) + "…" : desc;
        }
        return ef.getCode();
    }

    private boolean isValidExtractedFinding(ExtractedFinding ef) {
        if (ef.getCode() == null || ef.getCode().isBlank()) return false;
        // A null field means the document did not state it, which is valid and expected:
        // the AI service returns null rather than inventing a value. Only a value that is
        // PRESENT and unparseable makes the finding invalid.
        if (ef.getSeverity() != null && !isValidEnum(FindingSeverity.class, ef.getSeverity())) return false;
        if (ef.getStatus() != null && !isValidEnum(FindingStatus.class, ef.getStatus())) return false;
        return true;
    }

    private <T extends Enum<T>> boolean isValidEnum(Class<T> enumClass, String value) {
        if (value == null) return false;
        try {
            Enum.valueOf(enumClass, value);
            return true;
        } catch (IllegalArgumentException e) {
            return false;
        }
    }

    private DocumentDto toDto(Document d) {
        return new DocumentDto(
                d.getId(),
                d.getFilename(),
                d.getUploadedAt(),
                d.getStatus() != null ? d.getStatus().name() : null,
                d.getPageCount(),
                d.isDemoData()
        );
    }
}
