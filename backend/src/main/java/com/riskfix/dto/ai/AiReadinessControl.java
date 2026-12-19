package com.riskfix.dto.ai;

import lombok.AllArgsConstructor;
import lombok.Data;
import lombok.NoArgsConstructor;

@Data
@NoArgsConstructor
@AllArgsConstructor
public class AiReadinessControl {
    private String controlCode;
    private String controlName;
    private String riskLevel;
    private String rationale;
    private String evidenceGap;
    private Boolean predictedRecurrence;
}
