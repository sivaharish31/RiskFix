package com.riskfix.client;

import com.riskfix.dto.MemoryItemDto;
import com.riskfix.dto.ai.*;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.core.ParameterizedTypeReference;
import org.springframework.http.MediaType;
import org.springframework.stereotype.Component;
import org.springframework.web.client.RestClient;

import java.util.Collections;
import java.util.List;
import java.util.Optional;

@Component
public class AiMemoryClient {

    private static final Logger log = LoggerFactory.getLogger(AiMemoryClient.class);

    private final RestClient aiRestClient;
    private final RestClient readinessRestClient;

    public AiMemoryClient(RestClient aiRestClient,
                          @Qualifier("readinessRestClient") RestClient readinessRestClient) {
        this.aiRestClient = aiRestClient;
        this.readinessRestClient = readinessRestClient;
    }

    public Optional<AiHealthResponse> getHealth() {
        try {
            AiHealthResponse response = aiRestClient.get()
                    .uri("/health")
                    .retrieve()
                    .body(AiHealthResponse.class);
            return Optional.ofNullable(response);
        } catch (Exception e) {
            log.warn("AI service /health unreachable: {}", e.getMessage());
            return Optional.empty();
        }
    }

    public Optional<AiExtractResponse> extract(AiExtractRequest request) {
        try {
            AiExtractResponse response = aiRestClient.post()
                    .uri("/extract")
                    .contentType(MediaType.APPLICATION_JSON)
                    .body(request)
                    .retrieve()
                    .body(AiExtractResponse.class);
            return Optional.ofNullable(response);
        } catch (Exception e) {
            log.warn("AI service /extract call failed: {}", e.getMessage());
            return Optional.empty();
        }
    }

    public Optional<AiRetainResponse> retain(AiRetainRequest request) {
        try {
            AiRetainResponse response = aiRestClient.post()
                    .uri("/retain")
                    .contentType(MediaType.APPLICATION_JSON)
                    .body(request)
                    .retrieve()
                    .body(AiRetainResponse.class);
            return Optional.ofNullable(response);
        } catch (Exception e) {
            log.warn("AI service /retain call failed: {}", e.getMessage());
            return Optional.empty();
        }
    }

    public Optional<AiAnswerResponse> answer(AiAnswerRequest request) {
        try {
            AiAnswerResponse response = aiRestClient.post()
                    .uri("/answer")
                    .contentType(MediaType.APPLICATION_JSON)
                    .body(request)
                    .retrieve()
                    .body(AiAnswerResponse.class);
            return Optional.ofNullable(response);
        } catch (Exception e) {
            log.warn("AI service /answer call failed: {}", e.getMessage());
            return Optional.empty();
        }
    }

    public List<MemoryItemDto> getRecentMemories(int limit) {
        try {
            List<MemoryItemDto> response = aiRestClient.get()
                    .uri("/memory/recent?limit={limit}", limit)
                    .retrieve()
                    .body(new ParameterizedTypeReference<List<MemoryItemDto>>() {});
            return response != null ? response : Collections.emptyList();
        } catch (Exception e) {
            log.warn("AI service /memory/recent call failed: {}", e.getMessage());
            return Collections.emptyList();
        }
    }

    public List<MemoryItemDto> searchMemories(String q) {
        try {
            List<MemoryItemDto> response = aiRestClient.get()
                    .uri("/memory/search?q={q}", q)
                    .retrieve()
                    .body(new ParameterizedTypeReference<List<MemoryItemDto>>() {});
            return response != null ? response : Collections.emptyList();
        } catch (Exception e) {
            log.warn("AI service /memory/search call failed: {}", e.getMessage());
            return Collections.emptyList();
        }
    }

    public Optional<AiRecurringResponse> getRecurringPatterns() {
        try {
            AiRecurringResponse response = aiRestClient.get()
                    .uri("/patterns/recurring?min_years=2")
                    .retrieve()
                    .body(AiRecurringResponse.class);
            return Optional.ofNullable(response);
        } catch (Exception e) {
            log.warn("AI service /patterns/recurring call failed: {}", e.getMessage());
            return Optional.empty();
        }
    }

    public Optional<AiRiskRemediationResponse> getRemediationRisk(int staleAfterMonths) {
        try {
            AiRiskRemediationResponse response = aiRestClient.get()
                    .uri("/risk/remediation?stale_after_months={staleAfterMonths}", staleAfterMonths)
                    .retrieve()
                    .body(AiRiskRemediationResponse.class);
            return Optional.ofNullable(response);
        } catch (Exception e) {
            log.warn("AI service /risk/remediation call failed: {}", e.getMessage());
            return Optional.empty();
        }
    }

    public Optional<AiReadinessResponse> getReadiness(int targetYear) {
        try {
            AiReadinessResponse response = readinessRestClient.get()
                    .uri("/readiness?target_year={targetYear}", targetYear)
                    .retrieve()
                    .body(AiReadinessResponse.class);
            return Optional.ofNullable(response);
        } catch (Exception e) {
            log.warn("AI service /readiness call failed: {}", e.getMessage());
            return Optional.empty();
        }
    }

    public Optional<AiMemoryModelResponse> getMentalModel() {
        try {
            AiMemoryModelResponse response = aiRestClient.get()
                    .uri("/memory/model")
                    .retrieve()
                    .body(AiMemoryModelResponse.class);
            return Optional.ofNullable(response);
        } catch (Exception e) {
            log.warn("AI service /memory/model call failed: {}", e.getMessage());
            return Optional.empty();
        }
    }

    public Optional<AiMemoryModelResponse> refreshMentalModel() {
        try {
            AiMemoryModelResponse response = aiRestClient.post()
                    .uri("/memory/model/refresh")
                    .contentType(MediaType.APPLICATION_JSON)
                    .retrieve()
                    .body(AiMemoryModelResponse.class);
            return Optional.ofNullable(response);
        } catch (Exception e) {
            log.warn("AI service /memory/model/refresh call failed: {}", e.getMessage());
            return Optional.empty();
        }
    }

    public Optional<List<AiMemoryModelTimelineEntry>> getMentalModelTimeline() {
        try {
            List<AiMemoryModelTimelineEntry> response = aiRestClient.get()
                    .uri("/memory/model/timeline")
                    .retrieve()
                    .body(new ParameterizedTypeReference<List<AiMemoryModelTimelineEntry>>() {});
            return Optional.ofNullable(response);
        } catch (Exception e) {
            log.warn("AI service /memory/model/timeline call failed: {}", e.getMessage());
            return Optional.empty();
        }
    }
}
