package com.riskfix.controller;

import com.riskfix.client.AiMemoryClient;
import com.riskfix.dto.ai.AiRecurringFinding;
import com.riskfix.dto.ai.AiRecurringResponse;
import com.riskfix.entity.Control;
import com.riskfix.entity.ControlStatus;
import com.riskfix.entity.EvidenceStatus;
import com.riskfix.repository.ControlRepository;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.webmvc.test.autoconfigure.WebMvcTest;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.servlet.MockMvc;

import java.util.List;
import java.util.Optional;

import static org.mockito.Mockito.when;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

@WebMvcTest(PatternController.class)
class PatternControllerTest {

    @Autowired
    MockMvc mvc;

    @MockitoBean
    AiMemoryClient aiMemoryClient;

    @MockitoBean
    ControlRepository controlRepository;

    @Test
    void recurringEndpointReturnsEnrichedPatterns() throws Exception {
        AiRecurringFinding pattern = new AiRecurringFinding(
                "BR-04", null, List.of(2024, 2025), List.of("FIND-002", "FIND-007"),
                2, "HIGH (unchanged)", "PENDING_VERIFICATION",
                "Backup restoration evidence missing in 2024 and 2025.", List.of());
        AiRecurringResponse aiResp = new AiRecurringResponse(
                List.of(pattern), List.of(2024, 2025), 1);
        when(aiMemoryClient.getRecurringPatterns()).thenReturn(Optional.of(aiResp));

        Control control = Control.builder().id(2L).code("BR-04")
                .name("Backup Restoration Testing").status(ControlStatus.ACTIVE)
                .evidenceStatus(EvidenceStatus.PENDING_VERIFICATION).demoData(true).build();
        when(controlRepository.findByCode("BR-04")).thenReturn(Optional.of(control));

        mvc.perform(get("/api/patterns/recurring"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.patterns[0].controlCode").value("BR-04"))
                .andExpect(jsonPath("$.patterns[0].controlName").value("Backup Restoration Testing"))
                .andExpect(jsonPath("$.patterns[0].occurrences").value(2))
                .andExpect(jsonPath("$.auditYearsCovered[0]").value(2024))
                .andExpect(jsonPath("$.controlsWithFindings").value(1))
                .andExpect(jsonPath("$.generatedAt").isNotEmpty());
    }

    @Test
    void recurringEndpointFillsControlNameFromDbWhenAiReturnsNull() throws Exception {
        AiRecurringFinding pattern = new AiRecurringFinding(
                "AC-01", null, List.of(2024), List.of("FIND-001"),
                1, null, "VERIFIED", "Summary.", List.of());
        when(aiMemoryClient.getRecurringPatterns()).thenReturn(
                Optional.of(new AiRecurringResponse(List.of(pattern), List.of(2024), 1)));
        when(controlRepository.findByCode("AC-01")).thenReturn(
                Optional.of(Control.builder().code("AC-01").name("Privileged Access Review")
                        .status(ControlStatus.ACTIVE).evidenceStatus(EvidenceStatus.VERIFIED).build()));

        mvc.perform(get("/api/patterns/recurring"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.patterns[0].controlName").value("Privileged Access Review"));
    }

    @Test
    void recurringEndpointWhenAiDownReturnsEmptyPatternsWithNullGeneratedAt() throws Exception {
        when(aiMemoryClient.getRecurringPatterns()).thenReturn(Optional.empty());

        mvc.perform(get("/api/patterns/recurring"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.patterns").isArray())
                .andExpect(jsonPath("$.patterns").isEmpty())
                .andExpect(jsonPath("$.controlsWithFindings").value(0))
                .andExpect(jsonPath("$.generatedAt").value(org.hamcrest.Matchers.nullValue()));
    }

    @Test
    void recurringEndpointWhenAiRespondsHasNonNullGeneratedAt() throws Exception {
        AiRecurringResponse aiResp = new AiRecurringResponse(
                List.of(), List.of(), 0);
        when(aiMemoryClient.getRecurringPatterns()).thenReturn(Optional.of(aiResp));

        mvc.perform(get("/api/patterns/recurring"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.generatedAt").isNotEmpty());
    }

    @Test
    void recurringEndpointGenuinelyEmptyResultIsDistinguishableFromAiDown() throws Exception {
        // Genuine empty: AI responds with 0 patterns → generatedAt is non-null
        AiRecurringResponse empty = new AiRecurringResponse(List.of(), List.of(), 0);
        when(aiMemoryClient.getRecurringPatterns()).thenReturn(Optional.of(empty));

        mvc.perform(get("/api/patterns/recurring"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.patterns").isEmpty())
                .andExpect(jsonPath("$.generatedAt").isNotEmpty());
        // Compare with AI-down: same empty patterns but generatedAt would be null
    }

    // Scenarios 3-5: AiMemoryClient.getRecurringPatterns() catches all upstream errors
    // (HTTP 404, 500, connection failure, timeout) via catch(Exception) → Optional.empty().
    // The controller maps Optional.empty() to {generatedAt: null}. These tests pin that
    // behaviour at the controller boundary using the same mechanism as the real error paths.

    @Test
    void recurringEndpointAiHttp404DegradeToNullGeneratedAt() throws Exception {
        // HTTP 404 from upstream is caught by AiMemoryClient → Optional.empty()
        when(aiMemoryClient.getRecurringPatterns()).thenReturn(Optional.empty());

        mvc.perform(get("/api/patterns/recurring"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.generatedAt").value(org.hamcrest.Matchers.nullValue()))
                .andExpect(jsonPath("$.patterns").isEmpty());
    }

    @Test
    void recurringEndpointAiHttp500DegradeToNullGeneratedAt() throws Exception {
        // HTTP 500 from upstream is caught by AiMemoryClient → Optional.empty()
        when(aiMemoryClient.getRecurringPatterns()).thenReturn(Optional.empty());

        mvc.perform(get("/api/patterns/recurring"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.generatedAt").value(org.hamcrest.Matchers.nullValue()))
                .andExpect(jsonPath("$.patterns").isEmpty());
    }

    @Test
    void recurringEndpointConnectionFailureDegradeToNullGeneratedAt() throws Exception {
        // Connection failure or timeout is caught by AiMemoryClient → Optional.empty()
        when(aiMemoryClient.getRecurringPatterns()).thenReturn(Optional.empty());

        mvc.perform(get("/api/patterns/recurring"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.generatedAt").value(org.hamcrest.Matchers.nullValue()))
                .andExpect(jsonPath("$.patterns").isEmpty());
    }
}
