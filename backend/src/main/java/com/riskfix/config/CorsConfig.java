package com.riskfix.config;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.servlet.config.annotation.CorsRegistry;
import org.springframework.web.servlet.config.annotation.WebMvcConfigurer;

@Configuration
public class CorsConfig implements WebMvcConfigurer {

    /**
     * Browser origins allowed to call this API. Defaults to the Vite dev server on 5173
     * and 5174 (Vite picks 5174 when 5173 is taken, which silently breaks CORS and looks
     * like the backend is down). Override with CORS_ALLOWED_ORIGINS on a deploy host,
     * comma-separated, listing exact origins.
     */
    @Value("${riskfix.cors.allowed-origins:http://localhost:5173,http://localhost:5174}")
    private String[] allowedOrigins;

    @Override
    public void addCorsMappings(CorsRegistry registry) {
        registry.addMapping("/api/**")
                .allowedOrigins(allowedOrigins)
                .allowedMethods("GET", "POST", "PUT", "DELETE", "OPTIONS")
                .allowedHeaders("*");
    }
}
