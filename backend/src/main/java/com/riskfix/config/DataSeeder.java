package com.riskfix.config;

import com.riskfix.entity.*;
import com.riskfix.repository.ControlRepository;
import com.riskfix.repository.DocumentRepository;
import com.riskfix.repository.FindingRepository;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.boot.ApplicationArguments;
import org.springframework.boot.ApplicationRunner;
import org.springframework.stereotype.Component;

import java.time.Instant;

@Component
public class DataSeeder implements ApplicationRunner {

    private static final Logger log = LoggerFactory.getLogger(DataSeeder.class);

    private final DocumentRepository documentRepository;
    private final FindingRepository findingRepository;
    private final ControlRepository controlRepository;

    public DataSeeder(DocumentRepository documentRepository,
                      FindingRepository findingRepository,
                      ControlRepository controlRepository) {
        this.documentRepository = documentRepository;
        this.findingRepository = findingRepository;
        this.controlRepository = controlRepository;
    }

    @Override
    public void run(ApplicationArguments args) {
        if (findingRepository.count() > 0) {
            log.debug("Demo data already present — skipping seeder");
            return;
        }

        log.info("Seeding Nexora Technologies demo data...");

        Document doc = documentRepository.save(Document.builder()
                .filename("nexora-audit-2024.pdf")
                .uploadedAt(Instant.parse("2026-12-17T10:00:00Z"))
                .status(DocumentStatus.PROCESSED)
                .pageCount(12)
                .demoData(true)
                .build());

        controlRepository.save(Control.builder()
                .code("AC-01")
                .name("Privileged Access Review")
                .status(ControlStatus.ACTIVE)
                .lastReviewedAt(Instant.parse("2026-10-01T00:00:00Z"))
                .evidenceStatus(EvidenceStatus.VERIFIED)
                .demoData(true)
                .build());

        controlRepository.save(Control.builder()
                .code("BR-04")
                .name("Backup Restoration Testing")
                .status(ControlStatus.ACTIVE)
                .lastReviewedAt(Instant.parse("2026-09-01T00:00:00Z"))
                .evidenceStatus(EvidenceStatus.PENDING_VERIFICATION)
                .demoData(true)
                .build());

        controlRepository.save(Control.builder()
                .code("DR-02")
                .name("Data Retention Policy")
                .status(ControlStatus.NEEDS_REVIEW)
                .lastReviewedAt(Instant.parse("2026-07-01T00:00:00Z"))
                .evidenceStatus(EvidenceStatus.MISSING)
                .demoData(true)
                .build());

        findingRepository.save(Finding.builder()
                .code("FIND-001")
                .title("Inconsistent privileged access reviews")
                .description("Privileged access reviews were inconsistent across Q1-Q3 2024. " +
                        "Quarterly access reviews have since been introduced as a remediation measure.")
                .severity(FindingSeverity.HIGH)
                .status(FindingStatus.REMEDIATED)
                .auditYear(2024)
                .controlCode("AC-01")
                .sourceDocument(doc)
                .demoData(true)
                .build());

        findingRepository.save(Finding.builder()
                .code("FIND-002")
                .title("Missing backup restoration evidence")
                .description("Backup restoration testing was performed but evidence of successful " +
                        "restoration tests was not retained. Backup testing procedure has been updated.")
                .severity(FindingSeverity.HIGH)
                .status(FindingStatus.IN_PROGRESS)
                .auditYear(2024)
                .controlCode("BR-04")
                .sourceDocument(doc)
                .demoData(true)
                .build());

        findingRepository.save(Finding.builder()
                .code("FIND-003")
                .title("Incomplete data retention documentation")
                .description("Data retention policy documentation was incomplete and lacked " +
                        "approval signatures. Retention policy has been updated; approval is pending.")
                .severity(FindingSeverity.MEDIUM)
                .status(FindingStatus.IN_PROGRESS)
                .auditYear(2024)
                .controlCode("DR-02")
                .sourceDocument(doc)
                .demoData(true)
                .build());

        log.info("Demo data seeded: 1 document, 3 controls, 3 findings");
    }
}
