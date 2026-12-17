package com.riskfix.dto;

import java.time.Instant;

public record DocumentDto(
        Long id,
        String filename,
        Instant uploadedAt,
        String status,
        Integer pageCount,
        boolean demoData
) {}
