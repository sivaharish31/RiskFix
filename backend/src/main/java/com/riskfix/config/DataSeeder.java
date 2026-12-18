package com.riskfix.config;

import com.riskfix.entity.*;
import com.riskfix.repository.ControlRepository;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.boot.ApplicationArguments;
import org.springframework.boot.ApplicationRunner;
import org.springframework.stereotype.Component;

import java.time.Instant;

@Component
public class DataSeeder implements ApplicationRunner {

    private static final Logger log = LoggerFactory.getLogger(DataSeeder.class);

    private final ControlRepository controlRepository;

    public DataSeeder(ControlRepository controlRepository) {
        this.controlRepository = controlRepository;
    }

    @Override
    public void run(ApplicationArguments args) {
        if (controlRepository.count() > 0) {
            log.debug("Demo controls already present — skipping seeder");
            return;
        }

        log.info("Seeding Nexora Technologies demo controls...");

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

        log.info("Demo data seeded: 3 controls (findings arrive via document upload)");
    }
}
