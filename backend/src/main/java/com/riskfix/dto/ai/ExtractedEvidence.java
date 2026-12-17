package com.riskfix.dto.ai;

import lombok.Data;
import lombok.NoArgsConstructor;
import lombok.AllArgsConstructor;

@Data
@NoArgsConstructor
@AllArgsConstructor
public class ExtractedEvidence {
    private String description;
    private String findingCode;
    private String status;
}
