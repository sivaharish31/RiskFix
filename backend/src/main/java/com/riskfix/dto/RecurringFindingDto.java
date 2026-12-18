package com.riskfix.dto;

import java.util.List;

public record RecurringFindingDto(
        String controlCode,
        String controlName,
        List<Integer> auditYears,
        List<String> findingCodes,
        Integer occurrences,
        String severityTrend,
        String latestEvidenceStatus,
        String summary,
        List<MemoryItemDto> supportingMemories
) {}
