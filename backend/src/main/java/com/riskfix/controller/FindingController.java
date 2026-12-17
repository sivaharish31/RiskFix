package com.riskfix.controller;

import com.riskfix.dto.FindingDto;
import com.riskfix.service.FindingService;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import java.util.List;

@RestController
@RequestMapping("/api")
public class FindingController {

    private final FindingService findingService;

    public FindingController(FindingService findingService) {
        this.findingService = findingService;
    }

    @GetMapping("/findings")
    public List<FindingDto> getFindings() {
        return findingService.getAllFindings();
    }
}
