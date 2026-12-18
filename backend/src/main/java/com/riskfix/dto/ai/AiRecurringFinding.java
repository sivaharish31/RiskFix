package com.riskfix.dto.ai;

import com.riskfix.dto.MemoryItemDto;
import lombok.Data;
import lombok.NoArgsConstructor;
import lombok.AllArgsConstructor;

import java.util.List;

@Data
@NoArgsConstructor
@AllArgsConstructor
public class AiRecurringFinding {
    private String controlCode;
    private String controlName;
    private List<Integer> auditYears;
    private List<String> findingCodes;
    private Integer occurrences;
    private String severityTrend;
    private String latestEvidenceStatus;
    private String summary;
    private List<MemoryItemDto> supportingMemories;
}
