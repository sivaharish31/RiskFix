package com.riskfix.dto;

public record ErrorResponse(
        String error,
        String message,
        boolean retryable
) {}
