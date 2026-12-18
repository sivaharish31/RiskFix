package com.riskfix.exception;

import lombok.Getter;

@Getter
public class DocumentProcessingException extends RuntimeException {
    private final String errorCode;
    private final boolean retryable;

    public DocumentProcessingException(String errorCode, String message, boolean retryable) {
        super(message);
        this.errorCode = errorCode;
        this.retryable = retryable;
    }
}
