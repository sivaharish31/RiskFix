package com.riskfix.controller;

import com.riskfix.client.AiMemoryClient;
import com.riskfix.dto.MemoryItemDto;
import org.springframework.web.bind.annotation.*;

import java.util.List;

@RestController
@RequestMapping("/api/memory")
public class MemoryController {

    private final AiMemoryClient aiMemoryClient;

    public MemoryController(AiMemoryClient aiMemoryClient) {
        this.aiMemoryClient = aiMemoryClient;
    }

    @GetMapping("/recent")
    public List<MemoryItemDto> recentMemories(
            @RequestParam(defaultValue = "20") int limit) {
        return aiMemoryClient.getRecentMemories(limit);
    }

    @GetMapping("/search")
    public List<MemoryItemDto> searchMemories(@RequestParam String q) {
        return aiMemoryClient.searchMemories(q);
    }
}
