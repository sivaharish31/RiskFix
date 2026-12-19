package com.riskfix.controller;

import com.riskfix.client.AiMemoryClient;
import com.riskfix.dto.*;
import com.riskfix.dto.ai.AiAnswerRequest;
import com.riskfix.dto.ai.AiAnswerRecords;
import com.riskfix.dto.ai.AiAnswerResponse;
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

        AiAnswerRequest aiReq = new AiAnswerRequest(
                request.question(),
                new AiAnswerRecords(findings, controls),
                null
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
}
