package com.riskfix.dto.ai;

import lombok.AllArgsConstructor;
import lombok.Data;
import lombok.NoArgsConstructor;

@Data
@NoArgsConstructor
@AllArgsConstructor
public class AiAtRiskEntry {
    private String findingCode;
    private String controlCode;
    private String controlName;
    private String claimedStatus;
    private String evidenceStatus;
    private String lastVerifiedAt;
    private Integer monthsSinceVerified;
    private String riskLevel;
    private String reason;
    private String recurredAs;
}
