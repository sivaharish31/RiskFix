package com.riskfix.dto.ai;

import lombok.Data;
import lombok.NoArgsConstructor;
import lombok.AllArgsConstructor;

import java.util.List;

@Data
@NoArgsConstructor
@AllArgsConstructor
public class AiExtractResponse {
    private List<ExtractedFinding> findings;
    private List<ExtractedControl> controls;
    private List<ExtractedEvidence> evidence;
}
