package com.riskfix.controller;

import tools.jackson.databind.ObjectMapper;
import com.riskfix.client.AiMemoryClient;
import com.riskfix.dto.ChatRecordDto;
import com.riskfix.dto.ChatRequest;
import com.riskfix.dto.MemoryItemDto;
import com.riskfix.dto.ai.AiAnswerRequest;
import com.riskfix.dto.ai.AiAnswerResponse;
import com.riskfix.service.ControlService;
import com.riskfix.service.FindingService;
import org.junit.jupiter.api.Test;
import org.mockito.ArgumentCaptor;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.webmvc.test.autoconfigure.WebMvcTest;
import org.springframework.http.MediaType;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.servlet.MockMvc;

import java.time.Instant;
import java.util.List;
import java.util.Optional;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.when;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

@WebMvcTest(ChatController.class)
class ChatControllerTest {

    @Autowired
    MockMvc mvc;

    @Autowired
    ObjectMapper objectMapper;

    @MockitoBean
    FindingService findingService;

    @MockitoBean
    ControlService controlService;

    @MockitoBean
    AiMemoryClient aiMemoryClient;

    @Test
    void chatReturnsAnswerWithMemories() throws Exception {
        when(findingService.getAllFindings()).thenReturn(List.of());
        when(controlService.getAllControls()).thenReturn(List.of());

        MemoryItemDto mem = new MemoryItemDto(
                "mem_001",
                "FIND-001: privileged access reviews were inconsistent",
                "experience",
                Instant.parse("2026-12-17T10:01:00Z"),
                "nexora-audit-2024.pdf",
                List.of("finding:FIND-001", "control:AC-01", "year:2024"));
        AiAnswerResponse aiResp = new AiAnswerResponse(
                "Yes. FIND-001 in the 2024 audit found inconsistent access reviews.",
                true,
                List.of(mem),
                List.of(new ChatRecordDto("FINDING", "FIND-001", "Inconsistent privileged access reviews")));
        when(aiMemoryClient.answer(any())).thenReturn(Optional.of(aiResp));

        mvc.perform(post("/api/chat")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content(objectMapper.writeValueAsString(new ChatRequest("test question", null))))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.usedMemory").value(true))
                .andExpect(jsonPath("$.memoriesUsed[0].id").value("mem_001"))
                .andExpect(jsonPath("$.records[0].id").value("FIND-001"));
    }

    @Test
    void memoriesUsedPassedThroughUnchanged() throws Exception {
        when(findingService.getAllFindings()).thenReturn(List.of());
        when(controlService.getAllControls()).thenReturn(List.of());

        MemoryItemDto mem1 = new MemoryItemDto("mem_a", "Memory A", "world",
                Instant.now(), "doc.pdf", List.of("tag:1"));
        MemoryItemDto mem2 = new MemoryItemDto("mem_b", "Memory B", "observation",
                Instant.now(), "doc.pdf", List.of("tag:2"));
        AiAnswerResponse aiResp = new AiAnswerResponse("Answer", true,
                List.of(mem1, mem2), List.of());
        when(aiMemoryClient.answer(any())).thenReturn(Optional.of(aiResp));

        mvc.perform(post("/api/chat")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"question\":\"test\"}"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.memoriesUsed").isArray())
                .andExpect(jsonPath("$.memoriesUsed.length()").value(2))
                .andExpect(jsonPath("$.memoriesUsed[0].id").value("mem_a"))
                .andExpect(jsonPath("$.memoriesUsed[1].id").value("mem_b"));
    }

    @Test
    void chatWhenAiDownReturnsGracefulResponse() throws Exception {
        when(findingService.getAllFindings()).thenReturn(List.of());
        when(controlService.getAllControls()).thenReturn(List.of());
        when(aiMemoryClient.answer(any())).thenReturn(Optional.empty());

        mvc.perform(post("/api/chat")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"question\":\"anything\"}"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.usedMemory").value(false))
                .andExpect(jsonPath("$.memoriesUsed").isArray())
                .andExpect(jsonPath("$.memoriesUsed").isEmpty());
    }

    @Test
    void chatWithEmptyQuestionReturns400() throws Exception {
        mvc.perform(post("/api/chat")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"question\":\"\"}"))
                .andExpect(status().isBadRequest())
                .andExpect(jsonPath("$.error").value("VALIDATION_ERROR"));
    }

    @Test
    void chatWithOversizedQuestionReturns400() throws Exception {
        String oversized = "a".repeat(2001);
        mvc.perform(post("/api/chat")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"question\":\"" + oversized + "\"}"))
                .andExpect(status().isBadRequest())
                .andExpect(jsonPath("$.error").value("VALIDATION_ERROR"));
    }

    @Test
    void compareEndpointSendsIdenticalRecordsWithOppositeMemoryFlag() throws Exception {
        when(findingService.getAllFindings()).thenReturn(List.of());
        when(controlService.getAllControls()).thenReturn(List.of());

        AiAnswerResponse withMemResp = new AiAnswerResponse(
                "With memory answer", true, List.of(), List.of());
        AiAnswerResponse noMemResp = new AiAnswerResponse(
                "Without memory answer", false, List.of(), List.of());
        ArgumentCaptor<AiAnswerRequest> captor = ArgumentCaptor.forClass(AiAnswerRequest.class);
        when(aiMemoryClient.answer(captor.capture()))
                .thenReturn(Optional.of(withMemResp))
                .thenReturn(Optional.of(noMemResp));

        mvc.perform(post("/api/chat/compare")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"question\":\"test question\"}"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.question").value("test question"))
                .andExpect(jsonPath("$.withMemory.answer").value("With memory answer"))
                .andExpect(jsonPath("$.withoutMemory.answer").value("Without memory answer"));

        List<AiAnswerRequest> captured = captor.getAllValues();
        assertThat(captured).hasSize(2);
        assertThat(captured.get(0).getQuestion()).isEqualTo(captured.get(1).getQuestion());
        assertThat(captured.get(0).getUseMemory()).isTrue();
        assertThat(captured.get(1).getUseMemory()).isFalse();
        assertThat(captured.get(0).getRecords()).isSameAs(captured.get(1).getRecords());
    }

    @Test
    void compareReturns503WhenFirstAiCallFails() throws Exception {
        when(findingService.getAllFindings()).thenReturn(List.of());
        when(controlService.getAllControls()).thenReturn(List.of());
        when(aiMemoryClient.answer(any())).thenReturn(Optional.empty());

        mvc.perform(post("/api/chat/compare")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"question\":\"test\"}"))
                .andExpect(status().isServiceUnavailable())
                .andExpect(jsonPath("$.error").value("AI_SERVICE_UNAVAILABLE"));
    }

    @Test
    void compareReturns503WhenSecondAiCallFails() throws Exception {
        when(findingService.getAllFindings()).thenReturn(List.of());
        when(controlService.getAllControls()).thenReturn(List.of());
        AiAnswerResponse firstResp = new AiAnswerResponse(
                "First answer", true, List.of(), List.of());
        when(aiMemoryClient.answer(any()))
                .thenReturn(Optional.of(firstResp))
                .thenReturn(Optional.empty());

        mvc.perform(post("/api/chat/compare")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"question\":\"test\"}"))
                .andExpect(status().isServiceUnavailable())
                .andExpect(jsonPath("$.error").value("AI_SERVICE_UNAVAILABLE"));
    }

    // ── useMemory on /api/chat tests (Fix 3) ──────────────────────────────────

    @Test
    void chatWithUseMemoryOmittedDefaultsToTrue() throws Exception {
        when(findingService.getAllFindings()).thenReturn(List.of());
        when(controlService.getAllControls()).thenReturn(List.of());
        ArgumentCaptor<AiAnswerRequest> captor = ArgumentCaptor.forClass(AiAnswerRequest.class);
        when(aiMemoryClient.answer(captor.capture())).thenReturn(
                Optional.of(new AiAnswerResponse("ans", true, List.of(), List.of())));

        mvc.perform(post("/api/chat")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"question\":\"test\"}"))
                .andExpect(status().isOk());

        assertThat(captor.getValue().getUseMemory()).isTrue();
    }

    @Test
    void chatWithUseMemoryTruePassesTrueToAi() throws Exception {
        when(findingService.getAllFindings()).thenReturn(List.of());
        when(controlService.getAllControls()).thenReturn(List.of());
        ArgumentCaptor<AiAnswerRequest> captor = ArgumentCaptor.forClass(AiAnswerRequest.class);
        when(aiMemoryClient.answer(captor.capture())).thenReturn(
                Optional.of(new AiAnswerResponse("ans", true, List.of(), List.of())));

        mvc.perform(post("/api/chat")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"question\":\"test\",\"useMemory\":true}"))
                .andExpect(status().isOk());

        assertThat(captor.getValue().getUseMemory()).isTrue();
    }

    @Test
    void chatWithUseMemoryFalsePassesFalseToAi() throws Exception {
        when(findingService.getAllFindings()).thenReturn(List.of());
        when(controlService.getAllControls()).thenReturn(List.of());
        ArgumentCaptor<AiAnswerRequest> captor = ArgumentCaptor.forClass(AiAnswerRequest.class);
        when(aiMemoryClient.answer(captor.capture())).thenReturn(
                Optional.of(new AiAnswerResponse("ans", false, List.of(), List.of())));

        mvc.perform(post("/api/chat")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"question\":\"test\",\"useMemory\":false}"))
                .andExpect(status().isOk());

        assertThat(captor.getValue().getUseMemory()).isFalse();
    }

    @Test
    void chatWithUseMemoryNullDefaultsToTrue() throws Exception {
        when(findingService.getAllFindings()).thenReturn(List.of());
        when(controlService.getAllControls()).thenReturn(List.of());
        ArgumentCaptor<AiAnswerRequest> captor = ArgumentCaptor.forClass(AiAnswerRequest.class);
        when(aiMemoryClient.answer(captor.capture())).thenReturn(
                Optional.of(new AiAnswerResponse("ans", true, List.of(), List.of())));

        mvc.perform(post("/api/chat")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"question\":\"test\",\"useMemory\":null}"))
                .andExpect(status().isOk());

        assertThat(captor.getValue().getUseMemory()).isTrue();
    }
}
