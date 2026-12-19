package com.riskfix.controller;

import com.riskfix.client.AiMemoryClient;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.webmvc.test.autoconfigure.WebMvcTest;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

@WebMvcTest(controllers = {HealthController.class})
class GlobalExceptionHandlerTest {

    @Autowired
    MockMvc mvc;

    @MockitoBean
    AiMemoryClient aiMemoryClient;

    @Test
    void unknownApiPathReturns404WithRetryableFalse() throws Exception {
        mvc.perform(get("/api/definitely-not-a-thing"))
                .andExpect(status().isNotFound())
                .andExpect(jsonPath("$.error").value("NOT_FOUND"))
                .andExpect(jsonPath("$.retryable").value(false));
    }

    @Test
    void unknownRootPathReturns404() throws Exception {
        mvc.perform(get("/not-a-real-path"))
                .andExpect(status().isNotFound())
                .andExpect(jsonPath("$.retryable").value(false));
    }
}
