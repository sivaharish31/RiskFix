package com.riskfix.dto.ai;

import com.riskfix.dto.ControlDto;
import com.riskfix.dto.FindingDto;
import lombok.AllArgsConstructor;
import lombok.Data;
import lombok.NoArgsConstructor;

import java.util.List;

@Data
@NoArgsConstructor
@AllArgsConstructor
public class AiAnswerRecords {
    private List<FindingDto> findings;
    private List<ControlDto> controls;
}
