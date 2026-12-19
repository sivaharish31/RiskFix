package com.riskfix.dto;

public record MemoryModelDto(
        String id,
        String name,
        String sourceQuery,
        String content,
        String contentFormat,
        Boolean isStale,
        String lastRefreshedAt,
        String createdAt,
        String status,
        String operationId
) {}
