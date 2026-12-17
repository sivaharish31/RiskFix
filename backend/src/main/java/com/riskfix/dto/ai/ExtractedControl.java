package com.riskfix.dto.ai;

import lombok.Data;
import lombok.NoArgsConstructor;
import lombok.AllArgsConstructor;

@Data
@NoArgsConstructor
@AllArgsConstructor
public class ExtractedControl {
    private String code;
    private String name;
    private String status;
    private String lastReviewedAt;
    private String evidenceStatus;
}
