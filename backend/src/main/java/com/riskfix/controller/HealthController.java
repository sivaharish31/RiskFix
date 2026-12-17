package com.riskfix.controller;

import com.riskfix.client.AiMemoryClient;
import com.riskfix.dto.HealthResponseDto;
import com.riskfix.dto.ai.AiHealthResponse;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import java.util.Optional;

@RestController
@RequestMapping("/api")
public class HealthController {

    private final AiMemoryClient aiMemoryClient;

    public HealthController(AiMemoryClient aiMemoryClient) {
        this.aiMemoryClient = aiMemoryClient;
    }

    @GetMapping("/health")
    public HealthResponseDto health() {
        Optional<AiHealthResponse> aiHealth = aiMemoryClient.getHealth();
        String aiStatus = aiHealth
                .map(h -> "UP".equalsIgnoreCase(h.getStatus()) ? "UP" : "DEGRADED")
                .orElse("DOWN");
        String hindsightStatus = aiHealth
                .map(h -> Boolean.TRUE.equals(h.getHindsightReachable()) ? "UP" : "DOWN")
                .orElse("UNKNOWN");
        return new HealthResponseDto("UP", aiStatus, hindsightStatus);
    }
}
