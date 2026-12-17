package com.riskfix.dto.ai;

import lombok.Data;
import lombok.NoArgsConstructor;
import lombok.AllArgsConstructor;

@Data
@NoArgsConstructor
@AllArgsConstructor
public class AiHealthResponse {
    private String status;
    private Boolean geminiReachable;
    private Boolean hindsightReachable;
    private String bankId;
}
