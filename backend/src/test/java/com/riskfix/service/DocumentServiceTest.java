package com.riskfix.service;

import com.riskfix.client.AiMemoryClient;
import com.riskfix.dto.UploadResponseDto;
import com.riskfix.dto.ai.*;
import com.riskfix.entity.*;
import com.riskfix.repository.*;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.InjectMocks;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;
import org.springframework.mock.web.MockMultipartFile;

import java.time.Instant;
import java.util.List;
import java.util.Optional;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.*;

@ExtendWith(MockitoExtension.class)
class DocumentServiceTest {

    @Mock DocumentRepository documentRepository;
    @Mock FindingRepository findingRepository;
    @Mock ControlRepository controlRepository;
    @Mock EvidenceRepository evidenceRepository;
    @Mock TextExtractionService textExtractionService;
    @Mock AiMemoryClient aiMemoryClient;

    @InjectMocks DocumentService documentService;

    private Document savedDoc() {
        Document doc = Document.builder().id(1L).filename("test.pdf")
                .uploadedAt(Instant.now()).status(DocumentStatus.UPLOADED).demoData(false).build();
        when(documentRepository.save(any())).thenReturn(doc);
        return doc;
    }

    private MockMultipartFile pdf() {
        return new MockMultipartFile("file", "test.pdf", "application/pdf", new byte[0]);
    }

    @Test
    void invalidAiSeverityDropped() {
        savedDoc();
        when(textExtractionService.extractTextAndPageCount(any())).thenReturn(
                new TextExtractionService.ExtractionResult("x".repeat(300), 0));

        ExtractedFinding bad = new ExtractedFinding("FIND-999", "Title", "Desc",
                "SUPER_BAD_SEVERITY", "OPEN", 2024, "AC-01");
        AiExtractResponse aiResp = new AiExtractResponse(List.of(bad), List.of(), List.of());
        when(aiMemoryClient.extract(any())).thenReturn(Optional.of(aiResp));
        when(aiMemoryClient.retain(any())).thenReturn(Optional.of(new AiRetainResponse(0, List.of())));

        UploadResponseDto result = documentService.uploadDocument(pdf());

        assertThat(result.findingsExtracted()).isZero();
        verify(findingRepository, never()).save(any());
    }

    @Test
    void controlWithNullNameIsDroppedGracefully() {
        savedDoc();
        when(textExtractionService.extractTextAndPageCount(any())).thenReturn(
                new TextExtractionService.ExtractionResult("x".repeat(300), 0));

        ExtractedControl nullNameControl = new ExtractedControl("AC-01", null, "ACTIVE", null, "VERIFIED");
        AiExtractResponse aiResp = new AiExtractResponse(List.of(), List.of(nullNameControl), List.of());
        when(aiMemoryClient.extract(any())).thenReturn(Optional.of(aiResp));
        when(aiMemoryClient.retain(any())).thenReturn(Optional.of(new AiRetainResponse(0, List.of())));

        UploadResponseDto result = documentService.uploadDocument(pdf());

        assertThat(result.status()).isEqualTo("PROCESSED");
        verify(controlRepository, never()).save(any());
    }

    @Test
    void firstUploadInsertsFinding() {
        savedDoc();
        when(textExtractionService.extractTextAndPageCount(any())).thenReturn(
                new TextExtractionService.ExtractionResult("x".repeat(300), 0));
        when(findingRepository.findByCode("FIND-001")).thenReturn(Optional.empty());

        ExtractedFinding ef = new ExtractedFinding("FIND-001",
                "Inconsistent privileged access reviews", "Desc", "HIGH", "OPEN", 2024, "AC-01");
        when(aiMemoryClient.extract(any())).thenReturn(
                Optional.of(new AiExtractResponse(List.of(ef), List.of(), List.of())));
        Finding saved = Finding.builder().id(10L).code("FIND-001").build();
        when(findingRepository.save(any())).thenReturn(saved);
        when(aiMemoryClient.retain(any())).thenReturn(Optional.of(new AiRetainResponse(1, List.of("mem_1"))));

        UploadResponseDto result = documentService.uploadDocument(pdf());

        assertThat(result.findingsExtracted()).isEqualTo(1);
        verify(findingRepository).save(any());
    }

    @Test
    void secondUploadUpdatesFindingSeverityAndStatus() {
        savedDoc();
        when(textExtractionService.extractTextAndPageCount(any())).thenReturn(
                new TextExtractionService.ExtractionResult("x".repeat(300), 0));

        Finding existing = Finding.builder().id(10L).code("FIND-001")
                .severity(FindingSeverity.LOW).status(FindingStatus.OPEN)
                .demoData(false).build();
        when(findingRepository.findByCode("FIND-001")).thenReturn(Optional.of(existing));
        when(findingRepository.save(any())).thenReturn(existing);

        ExtractedFinding ef = new ExtractedFinding("FIND-001",
                "Inconsistent privileged access reviews", "Updated desc",
                "HIGH", "REMEDIATED", 2024, "AC-01");
        when(aiMemoryClient.extract(any())).thenReturn(
                Optional.of(new AiExtractResponse(List.of(ef), List.of(), List.of())));
        when(aiMemoryClient.retain(any())).thenReturn(Optional.of(new AiRetainResponse(1, List.of("mem_2"))));

        UploadResponseDto result = documentService.uploadDocument(pdf());

        assertThat(result.findingsExtracted()).isEqualTo(1);
        assertThat(existing.getSeverity()).isEqualTo(FindingSeverity.HIGH);
        assertThat(existing.getStatus()).isEqualTo(FindingStatus.REMEDIATED);
        verify(findingRepository).save(existing);
    }

    @Test
    void evidencePersistsWithEvidenceStatusField() {
        savedDoc();
        when(textExtractionService.extractTextAndPageCount(any())).thenReturn(
                new TextExtractionService.ExtractionResult("x".repeat(300), 0));

        ExtractedEvidence ee = new ExtractedEvidence("AC-01", "FIND-001",
                "Access logs reviewed", "VERIFIED", "2026-12-01T00:00:00Z");
        when(aiMemoryClient.extract(any())).thenReturn(
                Optional.of(new AiExtractResponse(List.of(), List.of(), List.of(ee))));
        when(aiMemoryClient.retain(any())).thenReturn(Optional.of(new AiRetainResponse(1, List.of())));

        documentService.uploadDocument(pdf());

        ArgumentCaptor<Evidence> captor = ArgumentCaptor.forClass(Evidence.class);
        verify(evidenceRepository).save(captor.capture());
        Evidence persisted = captor.getValue();
        assertThat(persisted.getStatus()).isEqualTo(EvidenceStatus.VERIFIED);
        assertThat(persisted.getControlCode()).isEqualTo("AC-01");
        assertThat(persisted.getFindingCode()).isEqualTo("FIND-001");
        assertThat(persisted.getObservedAt()).isEqualTo("2026-12-01T00:00:00Z");
    }

    @Test
    void evidenceWithNullEvidenceStatusIsDropped() {
        savedDoc();
        when(textExtractionService.extractTextAndPageCount(any())).thenReturn(
                new TextExtractionService.ExtractionResult("x".repeat(300), 0));

        ExtractedEvidence ee = new ExtractedEvidence("AC-01", "FIND-001", "Desc", null, null);
        when(aiMemoryClient.extract(any())).thenReturn(
                Optional.of(new AiExtractResponse(List.of(), List.of(), List.of(ee))));
        when(aiMemoryClient.retain(any())).thenReturn(Optional.of(new AiRetainResponse(0, List.of())));

        documentService.uploadDocument(pdf());

        verify(evidenceRepository, never()).save(any());
    }

    /**
     * The demo's middle step. A remediation report states status but NOT severity, so the
     * AI service correctly returns severity=null. The existing finding must keep the
     * severity the original audit established and still take the new status.
     */
    @Test
    void remediationWithNullSeverityUpdatesStatusAndKeepsSeverity() {
        savedDoc();
        when(textExtractionService.extractTextAndPageCount(any())).thenReturn(
                new TextExtractionService.ExtractionResult("x".repeat(300), 0));

        Finding existing = Finding.builder()
                .id(10L).code("FIND-001").title("Inconsistent privileged access reviews")
                .severity(FindingSeverity.HIGH).status(FindingStatus.OPEN)
                .auditYear(2024).controlCode("AC-01").demoData(false).build();
        when(findingRepository.findByCode("FIND-001")).thenReturn(Optional.of(existing));
        when(findingRepository.save(any())).thenAnswer(inv -> inv.getArgument(0));

        // severity null, as a real remediation document yields
        ExtractedFinding remediated = new ExtractedFinding("FIND-001", null,
                "Quarterly access reviews introduced", null, "REMEDIATED", 2025, "AC-01");
        AiExtractResponse aiResp = new AiExtractResponse(List.of(remediated), List.of(), List.of());
        when(aiMemoryClient.extract(any())).thenReturn(Optional.of(aiResp));
        when(aiMemoryClient.retain(any())).thenReturn(Optional.of(new AiRetainResponse(1, List.of())));

        UploadResponseDto result = documentService.uploadDocument(pdf());

        assertThat(result.findingsExtracted()).isEqualTo(1);

        ArgumentCaptor<Finding> captor = ArgumentCaptor.forClass(Finding.class);
        verify(findingRepository).save(captor.capture());
        Finding updated = captor.getValue();
        assertThat(updated.getStatus()).isEqualTo(FindingStatus.REMEDIATED);
        assertThat(updated.getSeverity()).isEqualTo(FindingSeverity.HIGH);
        assertThat(updated.getAuditYear()).isEqualTo(2025);
    }

    // ── Nullable severity tests (Issue #13) ──────────────────────────────────

    @Test
    void findingWithNullSeverityIsInsertedNotDropped() {
        savedDoc();
        when(textExtractionService.extractTextAndPageCount(any())).thenReturn(
                new TextExtractionService.ExtractionResult("x".repeat(300), 0));
        when(findingRepository.findByCode("FIND-NEW")).thenReturn(Optional.empty());
        ExtractedFinding ef = new ExtractedFinding(
                "FIND-NEW", "New finding", "Desc", null, "OPEN", 2026, "AC-01");
        when(aiMemoryClient.extract(any())).thenReturn(
                Optional.of(new AiExtractResponse(List.of(ef), List.of(), List.of())));
        ArgumentCaptor<Finding> captor = ArgumentCaptor.forClass(Finding.class);
        when(findingRepository.save(captor.capture())).thenAnswer(inv -> inv.getArgument(0));
        when(aiMemoryClient.retain(any())).thenReturn(Optional.of(new AiRetainResponse(1, List.of())));

        UploadResponseDto result = documentService.uploadDocument(pdf());

        assertThat(result.findingsExtracted()).isEqualTo(1);
        assertThat(captor.getValue().getSeverity()).isNull();
    }

    /**
     * A new finding whose status is unknown cannot be inserted safely; it is skipped with
     * a warning. Severity is now nullable and does not block insertion on its own.
     */
    @Test
    void newFindingWithNullStatusIsSkipped() {
        savedDoc();
        when(textExtractionService.extractTextAndPageCount(any())).thenReturn(
                new TextExtractionService.ExtractionResult("x".repeat(300), 0));
        when(findingRepository.findByCode("FIND-404")).thenReturn(Optional.empty());

        ExtractedFinding orphan = new ExtractedFinding("FIND-404", "Never audited", "Desc",
                "HIGH", null, 2025, "AC-01");
        AiExtractResponse aiResp = new AiExtractResponse(List.of(orphan), List.of(), List.of());
        when(aiMemoryClient.extract(any())).thenReturn(Optional.of(aiResp));
        when(aiMemoryClient.retain(any())).thenReturn(Optional.of(new AiRetainResponse(0, List.of())));

        UploadResponseDto result = documentService.uploadDocument(pdf());

        assertThat(result.findingsExtracted()).isZero();
        verify(findingRepository, never()).save(any());
    }

    @Test
    void findingWithNullSeverityThenUpdatedBySeverityDocument() {
        savedDoc();
        when(textExtractionService.extractTextAndPageCount(any())).thenReturn(
                new TextExtractionService.ExtractionResult("x".repeat(300), 0));

        Finding existing = Finding.builder().id(10L).code("FIND-001").title("T")
                .severity(null).status(FindingStatus.OPEN)
                .auditYear(2024).demoData(false).build();
        when(findingRepository.findByCode("FIND-001")).thenReturn(Optional.of(existing));
        when(findingRepository.save(any())).thenReturn(existing);

        ExtractedFinding ef = new ExtractedFinding(
                "FIND-001", "T", "Desc", "HIGH", "REMEDIATED", 2025, "AC-01");
        when(aiMemoryClient.extract(any())).thenReturn(
                Optional.of(new AiExtractResponse(List.of(ef), List.of(), List.of())));
        when(aiMemoryClient.retain(any())).thenReturn(Optional.of(new AiRetainResponse(1, List.of())));

        documentService.uploadDocument(pdf());

        assertThat(existing.getSeverity()).isEqualTo(FindingSeverity.HIGH);
        assertThat(existing.getStatus()).isEqualTo(FindingStatus.REMEDIATED);
    }

    @Test
    void existingSeverityPreservedWhenIncomingIsNull() {
        savedDoc();
        when(textExtractionService.extractTextAndPageCount(any())).thenReturn(
                new TextExtractionService.ExtractionResult("x".repeat(300), 0));

        Finding existing = Finding.builder().id(5L).code("FIND-005").title("T")
                .severity(FindingSeverity.HIGH).status(FindingStatus.OPEN)
                .auditYear(2024).demoData(false).build();
        when(findingRepository.findByCode("FIND-005")).thenReturn(Optional.of(existing));
        when(findingRepository.save(any())).thenReturn(existing);

        ExtractedFinding ef = new ExtractedFinding(
                "FIND-005", "T", "Desc", null, "OPEN", 2024, "AC-01");
        when(aiMemoryClient.extract(any())).thenReturn(
                Optional.of(new AiExtractResponse(List.of(ef), List.of(), List.of())));
        when(aiMemoryClient.retain(any())).thenReturn(Optional.of(new AiRetainResponse(1, List.of())));

        documentService.uploadDocument(pdf());

        assertThat(existing.getSeverity()).isEqualTo(FindingSeverity.HIGH);
    }

    // ── Year-guard tests (Issue #28) ──────────────────────────────────────────

    private Finding existingFinding(int auditYear, String status, String severity) {
        return Finding.builder().id(10L).code("FIND-001").title("T").description("Old desc")
                .severity(FindingSeverity.valueOf(severity))
                .status(FindingStatus.valueOf(status))
                .auditYear(auditYear).demoData(false).build();
    }

    private void stubUploadWithFinding(Finding existing, ExtractedFinding incoming) {
        savedDoc();
        when(textExtractionService.extractTextAndPageCount(any())).thenReturn(
                new TextExtractionService.ExtractionResult("x".repeat(300), 0));
        when(findingRepository.findByCode("FIND-001")).thenReturn(Optional.of(existing));
        when(findingRepository.save(any())).thenReturn(existing);
        when(aiMemoryClient.extract(any())).thenReturn(
                Optional.of(new AiExtractResponse(List.of(incoming), List.of(), List.of())));
        when(aiMemoryClient.retain(any())).thenReturn(Optional.of(new AiRetainResponse(1, List.of())));
    }

    @Test
    void newerDocumentAppliesStatusYearAndSeverity() {
        Finding existing = existingFinding(2024, "OPEN", "LOW");
        ExtractedFinding incoming = new ExtractedFinding(
                "FIND-001", "T", "Desc", "HIGH", "REMEDIATED", 2025, "AC-01");
        stubUploadWithFinding(existing, incoming);

        documentService.uploadDocument(pdf());

        assertThat(existing.getStatus()).isEqualTo(FindingStatus.REMEDIATED);
        assertThat(existing.getAuditYear()).isEqualTo(2025);
        assertThat(existing.getSeverity()).isEqualTo(FindingSeverity.HIGH);
    }

    @Test
    void olderDocumentDoesNotOverwriteStatusYearOrSeverity() {
        Finding existing = existingFinding(2025, "REMEDIATED", "HIGH");
        ExtractedFinding incoming = new ExtractedFinding(
                "FIND-001", "T", "Updated desc", "LOW", "OPEN", 2024, "AC-01");
        stubUploadWithFinding(existing, incoming);

        documentService.uploadDocument(pdf());

        assertThat(existing.getStatus()).isEqualTo(FindingStatus.REMEDIATED);
        assertThat(existing.getAuditYear()).isEqualTo(2025);
        assertThat(existing.getSeverity()).isEqualTo(FindingSeverity.HIGH);
    }

    @Test
    void equalYearsApplyIncomingValues() {
        Finding existing = existingFinding(2024, "OPEN", "LOW");
        ExtractedFinding incoming = new ExtractedFinding(
                "FIND-001", "T", "Desc", "HIGH", "REMEDIATED", 2024, "AC-01");
        stubUploadWithFinding(existing, incoming);

        documentService.uploadDocument(pdf());

        assertThat(existing.getStatus()).isEqualTo(FindingStatus.REMEDIATED);
        assertThat(existing.getSeverity()).isEqualTo(FindingSeverity.HIGH);
    }

    @Test
    void incomingNullYearAppliesValues() {
        Finding existing = existingFinding(2025, "OPEN", "LOW");
        ExtractedFinding incoming = new ExtractedFinding(
                "FIND-001", "T", "Desc", "HIGH", "REMEDIATED", null, "AC-01");
        stubUploadWithFinding(existing, incoming);

        documentService.uploadDocument(pdf());

        assertThat(existing.getStatus()).isEqualTo(FindingStatus.REMEDIATED);
        assertThat(existing.getSeverity()).isEqualTo(FindingSeverity.HIGH);
    }

    @Test
    void olderDocumentDoesNotOverwriteSeverity() {
        Finding existing = existingFinding(2025, "REMEDIATED", "HIGH");
        ExtractedFinding incoming = new ExtractedFinding(
                "FIND-001", "T", "Desc", "LOW", "OPEN", 2024, "AC-01");
        stubUploadWithFinding(existing, incoming);

        documentService.uploadDocument(pdf());

        assertThat(existing.getSeverity()).isEqualTo(FindingSeverity.HIGH);
    }

    @Test
    void olderDocumentCanStillUpdateDescription() {
        Finding existing = existingFinding(2025, "REMEDIATED", "HIGH");
        ExtractedFinding incoming = new ExtractedFinding(
                "FIND-001", "T", "New description from older doc", "LOW", "OPEN", 2024, "AC-01");
        stubUploadWithFinding(existing, incoming);

        documentService.uploadDocument(pdf());

        assertThat(existing.getDescription()).isEqualTo("New description from older doc");
        assertThat(existing.getStatus()).isEqualTo(FindingStatus.REMEDIATED);
    }

    @Test
    void olderDocumentDoesNotOverwriteSourceDocument() {
        Document newerDoc = Document.builder().id(99L).filename("2025-report.pdf")
                .uploadedAt(Instant.now()).status(DocumentStatus.PROCESSED).demoData(false).build();
        Finding existing = Finding.builder().id(10L).code("FIND-001").title("T").description("D")
                .severity(FindingSeverity.HIGH).status(FindingStatus.REMEDIATED)
                .auditYear(2025).sourceDocument(newerDoc).demoData(false).build();
        ExtractedFinding incoming = new ExtractedFinding(
                "FIND-001", "T", "Updated desc", "LOW", "OPEN", 2024, "AC-01");
        stubUploadWithFinding(existing, incoming);

        documentService.uploadDocument(pdf());

        assertThat(existing.getSourceDocument()).isEqualTo(newerDoc);
        assertThat(existing.getStatus()).isEqualTo(FindingStatus.REMEDIATED);
        assertThat(existing.getAuditYear()).isEqualTo(2025);
    }

    @Test
    void storedNullYearAppliesIncomingValues() {
        Finding existing = Finding.builder().id(10L).code("FIND-001").title("T").description("D")
                .severity(FindingSeverity.LOW).status(FindingStatus.OPEN)
                .auditYear(null).demoData(false).build();
        ExtractedFinding incoming = new ExtractedFinding(
                "FIND-001", "T", "Desc", "HIGH", "REMEDIATED", 2024, "AC-01");
        stubUploadWithFinding(existing, incoming);

        documentService.uploadDocument(pdf());

        assertThat(existing.getStatus()).isEqualTo(FindingStatus.REMEDIATED);
        assertThat(existing.getAuditYear()).isEqualTo(2024);
        assertThat(existing.getSeverity()).isEqualTo(FindingSeverity.HIGH);
    }
}
