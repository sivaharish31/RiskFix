package com.riskfix.controller;

import com.riskfix.client.AiMemoryClient;
import com.riskfix.dto.ai.AiMemoryModelResponse;
import com.riskfix.dto.ai.AiMemoryModelTimelineEntry;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.webmvc.test.autoconfigure.WebMvcTest;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.servlet.MockMvc;

import java.util.List;
import java.util.Optional;

import static org.mockito.Mockito.when;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

@WebMvcTest(MemoryController.class)
class MemoryControllerTest {

    @Autowired
    MockMvc mvc;

    @MockitoBean
    AiMemoryClient aiMemoryClient;

    @Test
    void memoryModelReturnsAiResponse() throws Exception {
        AiMemoryModelResponse ai = new AiMemoryModelResponse(
                "model_1", "Nexora compliance posture", null,
                "## Findings\nContent...", "markdown",
                false, "2026-12-18T09:00:00Z", "2026-12-17T10:00:00Z", null, null);
        when(aiMemoryClient.getMentalModel()).thenReturn(Optional.of(ai));

        mvc.perform(get("/api/memory/model"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.id").value("model_1"))
                .andExpect(jsonPath("$.contentFormat").value("markdown"))
                .andExpect(jsonPath("$.isStale").value(false));
    }

    @Test
    void memoryModelWhenAiDownReturnsIdNull() throws Exception {
        when(aiMemoryClient.getMentalModel()).thenReturn(Optional.empty());

        mvc.perform(get("/api/memory/model"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.id").value(org.hamcrest.Matchers.nullValue()));
    }

    @Test
    void memoryModelRefreshPassesThrough() throws Exception {
        AiMemoryModelResponse ai = new AiMemoryModelResponse(
                null, null, null, null, null, null, null, null, "queued", "op_123");
        when(aiMemoryClient.refreshMentalModel()).thenReturn(Optional.of(ai));

        mvc.perform(post("/api/memory/model/refresh"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.status").value("queued"))
                .andExpect(jsonPath("$.operationId").value("op_123"));
    }

    @Test
    void memoryModelTimelineReturnsListFromAi() throws Exception {
        AiMemoryModelTimelineEntry entry = new AiMemoryModelTimelineEntry(
                "snap_1", "2026-12-17T10:00:00Z", "nexora-audit-2024.pdf", "## Content", "markdown");
        when(aiMemoryClient.getMentalModelTimeline()).thenReturn(Optional.of(List.of(entry)));

        mvc.perform(get("/api/memory/model/timeline"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$[0].snapshotId").value("snap_1"))
                .andExpect(jsonPath("$[0].afterDocument").value("nexora-audit-2024.pdf"));
    }

    @Test
    void recentMemoriesEndpointStillWorks() throws Exception {
        when(aiMemoryClient.getRecentMemories(20)).thenReturn(List.of());

        mvc.perform(get("/api/memory/recent"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$").isArray());
    }
}
