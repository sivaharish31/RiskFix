package com.riskfix.dto.ai;

import lombok.AllArgsConstructor;
import lombok.Data;
import lombok.NoArgsConstructor;
import com.fasterxml.jackson.annotation.JsonInclude;

@Data
@NoArgsConstructor
@AllArgsConstructor
public class AiAnswerRequest {
    private String question;
    private AiAnswerRecords records;
    @JsonInclude(JsonInclude.Include.NON_NULL)
    private Boolean useMemory;
}
