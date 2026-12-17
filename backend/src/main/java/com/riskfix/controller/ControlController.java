package com.riskfix.controller;

import com.riskfix.dto.ControlDto;
import com.riskfix.service.ControlService;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import java.util.List;

@RestController
@RequestMapping("/api")
public class ControlController {

    private final ControlService controlService;

    public ControlController(ControlService controlService) {
        this.controlService = controlService;
    }

    @GetMapping("/controls")
    public List<ControlDto> getControls() {
        return controlService.getAllControls();
    }
}
