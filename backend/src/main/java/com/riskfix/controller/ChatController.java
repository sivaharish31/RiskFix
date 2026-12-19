package com.riskfix.controller;

import com.riskfix.client.AiMemoryClient;
import com.riskfix.dto.*;
import com.riskfix.dto.ai.AiAnswerRequest;
import com.riskfix.dto.ai.AiAnswerRecords;
import com.riskfix.dto.ai.AiAnswerResponse;
import com.riskfix.exception.AiServiceException;
import com.riskfix.service.ControlService;
import com.riskfix.service.FindingService;
import jakarta.validation.Valid;
import org.springframework.web.bind.annotation.*;

import java.util.List;
import java.util.Optional;

@RestController
@RequestMapping("/api")
public class ChatController {

    private final FindingService findingService;
    private final ControlService controlService;
    private final AiMemoryClient aiMemoryClient;

    public ChatController(FindingService findingService,
                          ControlService controlService,
                          AiMemoryClient aiMemoryClient) {
        this.findingService = findingService;
        this.controlService = controlService;
        this.aiMemoryClient = aiMemoryClient;
    }

    @PostMapping("/chat")
    public ChatResponseDto chat(@RequestBody @Valid ChatRequest request) {
        long start = System.currentTimeMillis();

        List<FindingDto> findings = findingService.getAllFindings();
        List<ControlDto> controls = controlService.getAllControls();

        // null and true both mean "use memory"; only explicit false disables it
        boolean resolvedUseMemory = !Boolean.FALSE.equals(request.useMemory());
        AiAnswerRequest aiReq = new AiAnswerRequest(
                request.question(),
                new AiAnswerRecords(findings, controls),
                resolvedUseMemory
        );

        Optional<AiAnswerResponse> resp = aiMemoryClient.answer(aiReq);
        long latencyMs = System.currentTimeMillis() - start;

        if (resp.isEmpty()) {
            return new ChatResponseDto(
                    "AI service is currently unavailable. Please try again shortly.",
                    false,
                    List.of(),
                    List.of(),
                    latencyMs
            );
        }

        AiAnswerResponse r = resp.get();
        return new ChatResponseDto(
                r.getAnswer(),
                r.isUsedMemory(),
                r.getMemoriesUsed() != null ? r.getMemoriesUsed() : List.of(),
                r.getRecords() != null ? r.getRecords() : List.of(),
                latencyMs
        );
    }

    @PostMapping("/chat/compare")
    public ChatCompareResponseDto compare(@RequestBody @Valid ChatRequest request) {
        List<FindingDto> findings = findingService.getAllFindings();
        List<ControlDto> controls = controlService.getAllControls();
        AiAnswerRecords records = new AiAnswerRecords(findings, controls);

        long start1 = System.currentTimeMillis();
        Optional<AiAnswerResponse> withMemOpt = aiMemoryClient.answer(
                new AiAnswerRequest(request.question(), records, true));
        long latency1 = System.currentTimeMillis() - start1;
        if (withMemOpt.isEmpty()) {
            throw new AiServiceException("AI service unavailable for comparison", null);
        }

        long start2 = System.currentTimeMillis();
        Optional<AiAnswerResponse> noMemOpt = aiMemoryClient.answer(
                new AiAnswerRequest(request.question(), records, false));
        long latency2 = System.currentTimeMillis() - start2;
        if (noMemOpt.isEmpty()) {
            throw new AiServiceException("AI service unavailable for comparison", null);
        }

        return new ChatCompareResponseDto(
                request.question(),
                toResponseDto(withMemOpt.get(), latency1),
                toResponseDto(noMemOpt.get(), latency2));
    }

    private ChatResponseDto toResponseDto(AiAnswerResponse r, long latencyMs) {
        return new ChatResponseDto(
                r.getAnswer(),
                r.isUsedMemory(),
                r.getMemoriesUsed() != null ? r.getMemoriesUsed() : List.of(),
                r.getRecords() != null ? r.getRecords() : List.of(),
                latencyMs);
    }
}
