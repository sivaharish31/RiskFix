package com.riskfix.dto;

public record HealthResponseDto(
        String status,
        String aiService,
        String hindsight
) {}
