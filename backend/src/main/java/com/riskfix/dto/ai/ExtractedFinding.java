package com.riskfix.dto.ai;

import lombok.Data;
import lombok.NoArgsConstructor;
import lombok.AllArgsConstructor;

@Data
@NoArgsConstructor
@AllArgsConstructor
public class ExtractedFinding {
    private String code;
    private String title;
    private String description;
    private String severity;
    private String status;
    private Integer auditYear;
    private String controlCode;
}
