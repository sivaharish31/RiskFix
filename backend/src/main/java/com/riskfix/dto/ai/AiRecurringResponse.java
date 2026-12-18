package com.riskfix.dto.ai;

import lombok.Data;
import lombok.NoArgsConstructor;
import lombok.AllArgsConstructor;

import java.util.List;

@Data
@NoArgsConstructor
@AllArgsConstructor
public class AiRecurringResponse {
    private List<AiRecurringFinding> patterns;
    private List<Integer> auditYearsCovered;
    private Integer controlsWithFindings;
}
