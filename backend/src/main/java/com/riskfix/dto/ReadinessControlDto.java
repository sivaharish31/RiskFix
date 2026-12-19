package com.riskfix.dto;

public record ReadinessControlDto(
        String controlCode,
        String controlName,
        String riskLevel,
        String rationale,
        String evidenceGap,
        Boolean predictedRecurrence
) {}
