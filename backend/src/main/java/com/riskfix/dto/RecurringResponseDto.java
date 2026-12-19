package com.riskfix.dto;

import java.util.List;

public record RecurringResponseDto(
        List<RecurringFindingDto> patterns,
        List<Integer> auditYearsCovered,
        Integer controlsWithFindings,
        String generatedAt
) {}
