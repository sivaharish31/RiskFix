package com.riskfix.dto;

public record ChatCompareResponseDto(
        String question,
        ChatResponseDto withMemory,
        ChatResponseDto withoutMemory
) {}
