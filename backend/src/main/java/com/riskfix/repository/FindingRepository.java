package com.riskfix.repository;

import com.riskfix.entity.Finding;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.stereotype.Repository;

import java.util.Optional;

@Repository
public interface FindingRepository extends JpaRepository<Finding, Long> {
    Optional<Finding> findByCode(String code);
}
