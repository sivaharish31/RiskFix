package com.riskfix.dto.ai;

import lombok.AllArgsConstructor;
import lombok.Data;
import lombok.NoArgsConstructor;

import java.util.List;

@Data
@NoArgsConstructor
@AllArgsConstructor
public class AiRiskRemediationResponse {
    private String generatedAt;
    private Integer staleAfterMonths;
    private List<AiAtRiskEntry> atRisk;
}
