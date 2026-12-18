package com.riskfix.dto;

public record FindingDto(
        Long id,
        String code,
        String title,
        String description,
        String severity,
        String status,
        Integer auditYear,
        String controlCode,
        Long sourceDocumentId,
        boolean demoData
) {}
