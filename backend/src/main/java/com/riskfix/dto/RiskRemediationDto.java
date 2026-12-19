package com.riskfix.dto;

import java.util.List;

public record RiskRemediationDto(
        String generatedAt,
        Integer staleAfterMonths,
        List<AtRiskEntryDto> atRisk
) {}
