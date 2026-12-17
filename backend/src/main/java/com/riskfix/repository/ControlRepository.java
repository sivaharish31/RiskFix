package com.riskfix.repository;

import com.riskfix.entity.Control;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.stereotype.Repository;

import java.util.Optional;

@Repository
public interface ControlRepository extends JpaRepository<Control, Long> {
    Optional<Control> findByCode(String code);
}
