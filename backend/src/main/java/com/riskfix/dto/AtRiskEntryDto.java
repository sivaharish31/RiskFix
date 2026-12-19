package com.riskfix.dto;

public record AtRiskEntryDto(
        String findingCode,
        String controlCode,
        String controlName,
        String claimedStatus,
        String evidenceStatus,
        String lastVerifiedAt,
        Integer monthsSinceVerified,
        String riskLevel,
        String reason,
        String recurredAs
) {}
