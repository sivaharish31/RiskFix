package com.riskfix.dto;

import java.time.Instant;

public record ControlDto(
        Long id,
        String code,
        String name,
        String status,
        Instant lastReviewedAt,
        String evidenceStatus,
        boolean demoData
) {}
