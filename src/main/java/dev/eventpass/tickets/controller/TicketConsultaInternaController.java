package dev.eventpass.tickets.controller;

import java.util.List;

import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import dev.eventpass.tickets.dto.response.TicketEmitidoResponse;
import dev.eventpass.tickets.service.TicketService;

@RestController
@RequestMapping("/api/v1/interno/ordenes")
public class TicketConsultaInternaController {

    private final TicketService ticketService;

    public TicketConsultaInternaController(TicketService ticketService) {
        this.ticketService = ticketService;
    }

    @GetMapping("/{ordenId}/tickets")
    public ResponseEntity<List<TicketEmitidoResponse>> listarTickets(
        @PathVariable Long ordenId
    ) {
        if (ordenId == null || ordenId <= 0) {
            return ResponseEntity.badRequest().build();
        }

        return ResponseEntity.ok(
            ticketService.listarTicketsPorOrden(ordenId)
        );
    }
}
