package com.riskfix.dto.ai;

import com.riskfix.dto.ChatRecordDto;
import com.riskfix.dto.MemoryItemDto;
import lombok.Data;
import lombok.NoArgsConstructor;
import lombok.AllArgsConstructor;

import java.util.List;

@Data
@NoArgsConstructor
@AllArgsConstructor
public class AiAnswerResponse {
    private String answer;
    private boolean usedMemory;
    private List<MemoryItemDto> memoriesUsed;
    private List<ChatRecordDto> records;
}
