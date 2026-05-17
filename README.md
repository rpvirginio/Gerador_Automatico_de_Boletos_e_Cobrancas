# Gerador Automatico de Boletos e Cobrancas

MVP SaaS para pequenas empresas com:
- cadastro de clientes
- geracao de cobrancas (boleto, PIX e link)
- envio automatico (email/WhatsApp simulado)
- lembrete antes do vencimento
- aviso de atraso
- controle de inadimplencia
- painel financeiro

## Arquitetura

- `backend/`: FastAPI + PostgreSQL + Celery + Redis
- `frontend/`: React (Vite)
- `docker-compose.yml`: sobe API, worker, beat, banco, redis e frontend

## Fluxo suportado

1. Cadastro do cliente
2. Gerar cobranca
3. Enviar boleto/PIX/link automaticamente
4. Monitorar status de pagamento
5. Enviar lembretes e avisos de atraso

## Subir com Docker

```bash
docker compose up --build
```

Servicos:
- API: `http://localhost:8000`
- Frontend: `http://localhost:5173`
- Swagger: `http://localhost:8000/docs`

## Configuracao

Backend (`backend/.env`):
```env
DATABASE_URL=postgresql+psycopg2://postgres:postgres@postgres:5432/billing
REDIS_URL=redis://redis:6379/0
DEFAULT_CURRENCY=BRL
API_TITLE=Gerador de Cobrancas
```

Frontend (`frontend/.env`):
```env
VITE_API_URL=http://localhost:8000
```

## Endpoints principais

- `POST /customers` cria cliente
- `GET /customers` lista clientes
- `GET /customers/{id}/history` historico de pagamentos (pagos)
- `POST /charges` gera cobranca (boleto, pix, payment_link)
- `GET /charges` lista cobrancas
- `POST /charges/{id}/send` reenvia cobranca
- `GET /charges/{id}/events` eventos da cobranca
- `POST /webhooks/payment` atualiza status (ex: pago)
- `GET /dashboard/summary` indicadores financeiros
- `GET /dashboard/delinquent-customers` lista de clientes inadimplentes

## Exemplo rapido (API)

Criar cliente:
```bash
curl -X POST http://localhost:8000/customers \
  -H "Content-Type: application/json" \
  -d "{\"name\":\"Loja Exemplo\",\"email\":\"financeiro@loja.com\",\"whatsapp\":\"+5511999999999\"}"
```

Gerar cobranca:
```bash
curl -X POST http://localhost:8000/charges \
  -H "Content-Type: application/json" \
  -d "{\"customer_id\":1,\"provider\":\"asaas\",\"kind\":\"pix\",\"amount\":299.90,\"due_date\":\"2026-03-20\",\"delivery_channel\":\"whatsapp\"}"
```

Confirmar pagamento via webhook:
```bash
curl -X POST http://localhost:8000/webhooks/payment \
  -H "Content-Type: application/json" \
  -d "{\"external_id\":\"asaas_abc123\",\"status\":\"paid\"}"
```

## Integracoes de pagamento

As integracoes com Asaas, Mercado Pago e Stripe estao em `backend/app/integrations/providers.py`.

No MVP, o provider e simulado para viabilizar teste fim-a-fim.  
Para producao, troque o `MockProvider` por clientes HTTP reais de cada gateway.

## Automacoes (Celery)

- `send_due_soon_reminders`: lembrete antes do vencimento
- `send_overdue_notices`: marca atraso e notifica automaticamente
- `monitor_payments`: sincroniza status de pagamento
