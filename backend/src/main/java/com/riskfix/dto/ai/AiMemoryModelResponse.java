package com.riskfix.dto.ai;

import lombok.AllArgsConstructor;
import lombok.Data;
import lombok.NoArgsConstructor;

@Data
@NoArgsConstructor
@AllArgsConstructor
public class AiMemoryModelResponse {
    private String id;
    private String name;
    private String sourceQuery;
    private String content;
    private String contentFormat;
    private Boolean isStale;
    private String lastRefreshedAt;
    private String createdAt;
    private String status;
    private String operationId;
}
