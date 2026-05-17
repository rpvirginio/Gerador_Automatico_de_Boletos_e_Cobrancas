import { useEffect, useMemo, useState } from "react";

const apiUrl = import.meta.env.VITE_API_URL || "http://localhost:8000";

function currency(value) {
  return Number(value || 0).toLocaleString("pt-BR", { style: "currency", currency: "BRL" });
}

function initialDueDate() {
  const date = new Date();
  date.setDate(date.getDate() + 7);
  return date.toISOString().slice(0, 10);
}

export default function App() {
  const [customers, setCustomers] = useState([]);
  const [charges, setCharges] = useState([]);
  const [dashboard, setDashboard] = useState({
    month: "",
    monthly_revenue: 0,
    overdue_count: 0,
    active_customers: 0,
    open_charges: 0,
  });
  const [delinquentCustomers, setDelinquentCustomers] = useState([]);
  const [message, setMessage] = useState("");

  const [customerForm, setCustomerForm] = useState({ name: "", email: "", whatsapp: "" });
  const [chargeForm, setChargeForm] = useState({
    customer_id: "",
    provider: "asaas",
    kind: "boleto",
    amount: "",
    due_date: initialDueDate(),
    delivery_channel: "email",
  });

  const selectedCustomer = useMemo(
    () => customers.find((customer) => String(customer.id) === String(chargeForm.customer_id)),
    [customers, chargeForm.customer_id],
  );

  async function loadData() {
    const [customersRes, chargesRes, dashboardRes, delinquentRes] = await Promise.all([
      fetch(`${apiUrl}/customers`),
      fetch(`${apiUrl}/charges`),
      fetch(`${apiUrl}/dashboard/summary`),
      fetch(`${apiUrl}/dashboard/delinquent-customers`),
    ]);

    const [customersData, chargesData, dashboardData, delinquentData] = await Promise.all([
      customersRes.json(),
      chargesRes.json(),
      dashboardRes.json(),
      delinquentRes.json(),
    ]);

    setCustomers(customersData);
    setCharges(chargesData);
    setDashboard(dashboardData);
    setDelinquentCustomers(delinquentData);
  }

  useEffect(() => {
    loadData().catch(() => setMessage("Erro ao carregar dados da API."));
  }, []);

  async function createCustomer(event) {
    event.preventDefault();
    setMessage("");
    const response = await fetch(`${apiUrl}/customers`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(customerForm),
    });
    if (!response.ok) {
      const payload = await response.json();
      setMessage(payload.detail || "Falha ao cadastrar cliente.");
      return;
    }

    setCustomerForm({ name: "", email: "", whatsapp: "" });
    await loadData();
    setMessage("Cliente cadastrado.");
  }

  async function createCharge(event) {
    event.preventDefault();
    setMessage("");
    const payload = {
      ...chargeForm,
      customer_id: Number(chargeForm.customer_id),
      amount: Number(chargeForm.amount),
    };
    const response = await fetch(`${apiUrl}/charges`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    if (!response.ok) {
      const errorPayload = await response.json();
      setMessage(errorPayload.detail || "Falha ao criar cobranca.");
      return;
    }

    setChargeForm((current) => ({ ...current, amount: "", due_date: initialDueDate() }));
    await loadData();
    setMessage("Cobranca criada e enviada.");
  }

  return (
    <div className="page">
      <header className="hero">
        <h1>Gerador Automatico de Cobrancas</h1>
        <p>SaaS para boletos, PIX e links com lembretes e monitoramento de inadimplencia.</p>
      </header>

      {message && <p className="message">{message}</p>}

      <section className="cards">
        <article className="card">
          <h3>Faturamento mensal</h3>
          <strong>{currency(dashboard.monthly_revenue)}</strong>
        </article>
        <article className="card">
          <h3>Clientes ativos</h3>
          <strong>{dashboard.active_customers}</strong>
        </article>
        <article className="card">
          <h3>Cobrancas em aberto</h3>
          <strong>{dashboard.open_charges}</strong>
        </article>
        <article className="card">
          <h3>Inadimplencia</h3>
          <strong>{dashboard.overdue_count}</strong>
        </article>
      </section>

      <section className="grid">
        <article className="panel">
          <h2>Cadastro de cliente</h2>
          <form onSubmit={createCustomer} className="form">
            <input
              placeholder="Nome"
              value={customerForm.name}
              onChange={(event) => setCustomerForm({ ...customerForm, name: event.target.value })}
              required
            />
            <input
              placeholder="E-mail"
              type="email"
              value={customerForm.email}
              onChange={(event) => setCustomerForm({ ...customerForm, email: event.target.value })}
              required
            />
            <input
              placeholder="WhatsApp (opcional)"
              value={customerForm.whatsapp}
              onChange={(event) => setCustomerForm({ ...customerForm, whatsapp: event.target.value })}
            />
            <button type="submit">Cadastrar cliente</button>
          </form>
        </article>

        <article className="panel">
          <h2>Gerar cobranca</h2>
          <form onSubmit={createCharge} className="form">
            <select
              value={chargeForm.customer_id}
              onChange={(event) => setChargeForm({ ...chargeForm, customer_id: event.target.value })}
              required
            >
              <option value="">Selecione o cliente</option>
              {customers.map((customer) => (
                <option key={customer.id} value={customer.id}>
                  {customer.name}
                </option>
              ))}
            </select>
            <select
              value={chargeForm.provider}
              onChange={(event) => setChargeForm({ ...chargeForm, provider: event.target.value })}
            >
              <option value="asaas">Asaas</option>
              <option value="mercadopago">Mercado Pago</option>
              <option value="stripe">Stripe</option>
            </select>
            <select value={chargeForm.kind} onChange={(event) => setChargeForm({ ...chargeForm, kind: event.target.value })}>
              <option value="boleto">Boleto</option>
              <option value="pix">PIX</option>
              <option value="payment_link">Link de pagamento</option>
            </select>
            <input
              type="number"
              min="1"
              step="0.01"
              placeholder="Valor"
              value={chargeForm.amount}
              onChange={(event) => setChargeForm({ ...chargeForm, amount: event.target.value })}
              required
            />
            <input
              type="date"
              value={chargeForm.due_date}
              onChange={(event) => setChargeForm({ ...chargeForm, due_date: event.target.value })}
              required
            />
            <select
              value={chargeForm.delivery_channel}
              onChange={(event) => setChargeForm({ ...chargeForm, delivery_channel: event.target.value })}
            >
              <option value="email">Enviar por e-mail</option>
              <option value="whatsapp">Enviar por WhatsApp</option>
              <option value="none">Nao enviar agora</option>
            </select>
            <button type="submit">Criar cobranca</button>
          </form>
          {selectedCustomer && (
            <p className="small">
              Envio para: {chargeForm.delivery_channel === "whatsapp" ? selectedCustomer.whatsapp || selectedCustomer.email : selectedCustomer.email}
            </p>
          )}
        </article>
      </section>

      <section className="panel table-wrap">
        <h2>Cobrancas recentes</h2>
        <table>
          <thead>
            <tr>
              <th>Cliente</th>
              <th>Tipo</th>
              <th>Valor</th>
              <th>Vencimento</th>
              <th>Status</th>
              <th>Link</th>
            </tr>
          </thead>
          <tbody>
            {charges.map((charge) => {
              const customer = customers.find((item) => item.id === charge.customer_id);
              return (
                <tr key={charge.id}>
                  <td>{customer?.name || `#${charge.customer_id}`}</td>
                  <td>{charge.kind}</td>
                  <td>{currency(charge.amount)}</td>
                  <td>{charge.due_date}</td>
                  <td>{charge.status}</td>
                  <td>
                    {charge.payment_url ? (
                      <a href={charge.payment_url} target="_blank" rel="noreferrer">
                        abrir
                      </a>
                    ) : (
                      "-"
                    )}
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </section>

      <section className="panel table-wrap">
        <h2>Clientes inadimplentes</h2>
        <table>
          <thead>
            <tr>
              <th>Cliente</th>
              <th>E-mail</th>
              <th>Cobrancas vencidas</th>
              <th>Total em atraso</th>
            </tr>
          </thead>
          <tbody>
            {delinquentCustomers.length === 0 && (
              <tr>
                <td colSpan={4}>Nenhum cliente inadimplente.</td>
              </tr>
            )}
            {delinquentCustomers.map((customer) => (
              <tr key={customer.customer_id}>
                <td>{customer.name}</td>
                <td>{customer.email}</td>
                <td>{customer.overdue_charges}</td>
                <td>{currency(customer.overdue_amount)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>
    </div>
  );
}
