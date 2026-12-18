package com.riskfix.dto.ai;

import lombok.AllArgsConstructor;
import lombok.Data;
import lombok.NoArgsConstructor;

@Data
@NoArgsConstructor
@AllArgsConstructor
public class AiAnswerRequest {
    private String question;
    private AiAnswerRecords records;
}
