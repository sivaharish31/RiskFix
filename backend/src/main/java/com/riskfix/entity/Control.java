package com.riskfix.entity;

import jakarta.persistence.*;
import lombok.*;

import java.time.Instant;

@Entity
@Table(name = "controls")
@Getter
@Setter
@Builder
@NoArgsConstructor
@AllArgsConstructor
public class Control {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false, unique = true)
    private String code;

    @Column(nullable = false)
    private String name;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false)
    private ControlStatus status;

    private Instant lastReviewedAt;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false)
    private EvidenceStatus evidenceStatus;

    @Builder.Default
    private boolean demoData = false;
}
