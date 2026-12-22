let data = null;
let cart = {};            // product_id -> quantity
let editingProductId = null;

function rupees(n) {
  return "₹" + Number(n).toLocaleString("en-IN",
    { minimumFractionDigits: 2, maximumFractionDigits: 2 });
}
function escapeHtml(text) {
  const div = document.createElement("div");
  div.textContent = text == null ? "" : String(text);
  return div.innerHTML;
}
function showMessage(text, type) {
  const box = document.getElementById("message");
  box.textContent = text;
  box.className = "message " + type;
  box.hidden = false;
  setTimeout(() => { box.hidden = true; }, 4500);
}
async function api(method, path, payload) {
  const response = await fetch(path, {
    method: method,
    headers: { "Content-Type": "application/json" },
    body: payload ? JSON.stringify(payload) : undefined
  });
  const result = await response.json();
  if (!response.ok) throw new Error(result.error || "Something went wrong.");
  return result;
}
async function loadData() {
  try {
    data = await api("GET", "/api/data");
    document.getElementById("shopName").textContent = data.shop_name;
    renderAll();
  } catch (error) {
    showMessage("Could not connect to the Python server. Is the app running?", "error");
  }
}

// ---------- tabs ----------
function showView(name) {
  document.querySelectorAll(".tab").forEach(t =>
    t.classList.toggle("active", t.dataset.view === name));
  document.querySelectorAll(".view").forEach(v =>
    v.classList.toggle("active", v.id === "view-" + name));
}
document.querySelectorAll(".tab").forEach(tab =>
  tab.addEventListener("click", () => showView(tab.dataset.view)));

// ---------- new bill ----------
function renderProducts() {
  const query = document.getElementById("productSearch").value.toLowerCase();
  const products = data.products.filter(p =>
    p.name.toLowerCase().includes(query) || p.category.toLowerCase().includes(query));
  document.getElementById("productGrid").innerHTML = products.length
    ? products.map(p => `
      <button class="product-tile ${p.stock <= 0 ? "out" : ""}"
              onclick="addToCart(${p.id})" ${p.stock <= 0 ? "disabled" : ""}>
        <div class="pname">${escapeHtml(p.name)}</div>
        <div class="pcat">${escapeHtml(p.category)}</div>
        <div class="pprice">${rupees(p.price)}</div>
        <div class="pstock">${p.stock > 0 ? "Stock: " + p.stock : "Out of stock"}</div>
      </button>`).join("")
    : '<p class="empty">No products found.</p>';
}
function addToCart(productId) {
  const product = data.products.find(p => p.id === productId);
  const current = cart[productId] || 0;
  if (current + 1 > product.stock) {
    showMessage("Only " + product.stock + " left in stock for " + product.name + ".", "error");
    return;
  }
  cart[productId] = current + 1;
  renderCart();
}
function changeQty(productId, delta) {
  const product = data.products.find(p => p.id === productId);
  const next = (cart[productId] || 0) + delta;
  if (next > product.stock) {
    showMessage("Only " + product.stock + " left in stock for " + product.name + ".", "error");
    return;
  }
  if (next <= 0) delete cart[productId]; else cart[productId] = next;
  renderCart();
}
function cartTotals() {
  let subtotal = 0;
  Object.entries(cart).forEach(([id, qty]) => {
    const product = data.products.find(p => p.id === Number(id));
    if (product) subtotal += product.price * qty;
  });
  const discountPercent = parseFloat(document.getElementById("discountPercent").value) || 0;
  const gstPercent = parseFloat(document.getElementById("gstPercent").value) || 0;
  const discount = subtotal * discountPercent / 100;
  const gst = (subtotal - discount) * gstPercent / 100;
  return { subtotal, discount, gst, total: subtotal - discount + gst,
           discountPercent, gstPercent };
}
function renderCart() {
  const entries = Object.entries(cart);
  document.getElementById("cartItems").innerHTML = entries.length
    ? entries.map(([id, qty]) => {
        const p = data.products.find(x => x.id === Number(id));
        return `<div class="cart-row">
          <div><strong>${escapeHtml(p.name)}</strong>
            <div class="muted">${rupees(p.price)} × ${qty}</div></div>
          <div class="qty-controls">
            <button onclick="changeQty(${p.id}, -1)">−</button>
            <strong>${qty}</strong>
            <button onclick="changeQty(${p.id}, 1)">+</button>
          </div>
          <strong>${rupees(p.price * qty)}</strong>
        </div>`;
      }).join("")
    : '<p class="empty">No items yet. Click a product to add it.</p>';
  const t = cartTotals();
  document.getElementById("cartTotals").innerHTML = `
    <div class="total-row"><span>Subtotal</span><span>${rupees(t.subtotal)}</span></div>
    <div class="total-row"><span>Discount (${t.discountPercent}%)</span>
      <span>− ${rupees(t.discount)}</span></div>
    <div class="total-row"><span>GST (${t.gstPercent}%)</span>
      <span>+ ${rupees(t.gst)}</span></div>
    <div class="total-row grand"><span>Total Payable</span><span>${rupees(t.total)}</span></div>`;
}
document.getElementById("clearCart").addEventListener("click", () => { cart = {}; renderCart(); });
["discountPercent", "gstPercent"].forEach(id =>
  document.getElementById(id).addEventListener("input", renderCart));
document.getElementById("productSearch").addEventListener("input", renderProducts);

document.getElementById("generateBill").addEventListener("click", async () => {
  const items = Object.entries(cart).map(([id, qty]) =>
    ({ product_id: Number(id), quantity: qty }));
  if (!items.length) { showMessage("Add at least one product to the bill.", "error"); return; }
  try {
    const result = await api("POST", "/api/bills", {
      customer_name: document.getElementById("customerName").value,
      customer_phone: document.getElementById("customerPhone").value,
      payment_method: document.getElementById("paymentMethod").value,
      discount_percent: parseFloat(document.getElementById("discountPercent").value) || 0,
      gst_percent: parseFloat(document.getElementById("gstPercent").value) || 0,
      items: items
    });
    cart = {};
    document.getElementById("customerName").value = "";
    document.getElementById("customerPhone").value = "";
    showMessage(result.message, "success");
    await loadData();
    openBill(result.bill);
  } catch (error) { showMessage(error.message, "error"); }
});

// ---------- bill preview / print / download ----------
function billText(bill) {
  const line = "=".repeat(46), dash = "-".repeat(46);
  let text = line + "\n" + data.shop_name + "\nRetail Shop Billing System\n" + line + "\n";
  text += "Bill No : " + bill.bill_no + "\n";
  text += "Date    : " + bill.created_at.replace("T", " ") + "\n";
  text += "Customer: " + bill.customer_name + "\n";
  if (bill.customer_phone) text += "Phone   : " + bill.customer_phone + "\n";
  text += "Payment : " + bill.payment_method + "\n" + dash + "\n";
  bill.items.forEach(item => {
    text += item.product_name + "\n  " + rupees(item.price) + " x " + item.quantity +
            " = " + rupees(item.amount) + "\n";
  });
  text += dash + "\nSubtotal        : " + rupees(bill.subtotal) + "\n";
  if (bill.discount_amount)
    text += "Discount (" + bill.discount_percent + "%) : -" + rupees(bill.discount_amount) + "\n";
  if (bill.gst_amount)
    text += "GST (" + bill.gst_percent + "%)      : +" + rupees(bill.gst_amount) + "\n";
  text += line + "\nTOTAL PAYABLE   : " + rupees(bill.total) + "\n" + line +
          "\nThank you for shopping with us!";
  return text;
}
function openBill(bill) {
  document.getElementById("billPreview").textContent = billText(bill);
  document.getElementById("downloadPdf").href = "/api/bills/" + bill.id + ".pdf";
  document.getElementById("downloadTxt").href = "/api/bills/" + bill.id + ".txt";
  document.getElementById("billModal").hidden = false;
}
document.getElementById("closeModal").addEventListener("click", () =>
  document.getElementById("billModal").hidden = true);
document.getElementById("printBill").addEventListener("click", () => window.print());

// ---------- products page ----------
function renderProductTable() {
  const query = document.getElementById("stockSearch").value.toLowerCase();
  const products = data.products.filter(p =>
    p.name.toLowerCase().includes(query) || p.category.toLowerCase().includes(query));
  document.getElementById("productTable").innerHTML = products.length
    ? `<table><tr><th>Product</th><th>Category</th><th>Price</th><th>Stock</th><th></th></tr>` +
      products.map(p => `<tr>
        <td><strong>${escapeHtml(p.name)}</strong></td>
        <td>${escapeHtml(p.category)}</td>
        <td>${rupees(p.price)}</td>
        <td class="${p.stock <= 5 ? "stock-low" : ""}">${p.stock}</td>
        <td class="row-actions">
          <button class="small-btn" onclick="editProduct(${p.id})">Edit</button>
          <button class="small-btn danger" onclick="deleteProduct(${p.id})">Delete</button>
        </td></tr>`).join("") + "</table>"
    : '<p class="empty">No products found.</p>';
}
document.getElementById("stockSearch").addEventListener("input", renderProductTable);
function editProduct(id) {
  const p = data.products.find(x => x.id === id);
  editingProductId = id;
  document.getElementById("pName").value = p.name;
  document.getElementById("pCategory").value = p.category;
  document.getElementById("pPrice").value = p.price;
  document.getElementById("pStock").value = p.stock;
  document.getElementById("productFormTitle").textContent = "Edit Product";
  document.getElementById("productSubmit").textContent = "Save Changes";
  document.getElementById("productCancel").hidden = false;
}
async function deleteProduct(id) {
  const p = data.products.find(x => x.id === id);
  if (!confirm("Delete product '" + p.name + "'?")) return;
  try {
    const result = await api("DELETE", "/api/products/" + id);
    delete cart[id];
    showMessage(result.message, "success");
    await loadData();
  } catch (error) { showMessage(error.message, "error"); }
}
function resetProductForm() {
  editingProductId = null;
  document.getElementById("productForm").reset();
  document.getElementById("productFormTitle").textContent = "Add Product";
  document.getElementById("productSubmit").textContent = "Add Product";
  document.getElementById("productCancel").hidden = true;
}
document.getElementById("productCancel").addEventListener("click", resetProductForm);
document.getElementById("productForm").addEventListener("submit", async (event) => {
  event.preventDefault();
  const payload = {
    name: document.getElementById("pName").value,
    category: document.getElementById("pCategory").value,
    price: parseFloat(document.getElementById("pPrice").value),
    stock: parseInt(document.getElementById("pStock").value, 10)
  };
  try {
    const result = editingProductId
      ? await api("PUT", "/api/products/" + editingProductId, payload)
      : await api("POST", "/api/products", payload);
    resetProductForm();
    showMessage(result.message, "success");
    await loadData();
  } catch (error) { showMessage(error.message, "error"); }
});

// ---------- old bills ----------
function renderBills() {
  const query = document.getElementById("billSearch").value.toLowerCase();
  const bills = data.bills.filter(b =>
    b.bill_no.toLowerCase().includes(query) ||
    b.customer_name.toLowerCase().includes(query) ||
    b.customer_phone.toLowerCase().includes(query));
  document.getElementById("billList").innerHTML = bills.length
    ? bills.map(b => `<div class="bill-row">
        <div><span class="bno">${escapeHtml(b.bill_no)}</span>
          <div class="muted">${escapeHtml(b.customer_name)} ·
            ${b.created_at.replace("T", " ")} · ${escapeHtml(b.payment_method)} ·
            ${b.items.length} item(s)</div></div>
        <strong>${rupees(b.total)}</strong>
        <div>
          <button class="small-btn" onclick="viewBill(${b.id})">View / Print</button>
          <a class="small-btn" href="/api/bills/${b.id}.pdf">PDF</a>
        </div>
      </div>`).join("")
    : '<p class="empty">No bills found.</p>';
}
document.getElementById("billSearch").addEventListener("input", renderBills);
function viewBill(id) {
  const bill = data.bills.find(b => b.id === id);
  if (bill) openBill(bill);
}

// ---------- dashboard ----------
function renderDashboard() {
  const s = data.stats;
  document.getElementById("statsGrid").innerHTML = `
    <div class="stat-card"><label>TODAY'S SALES</label><span>${rupees(s.today_sales)}</span></div>
    <div class="stat-card"><label>BILLS TODAY</label><span>${s.today_bills}</span></div>
    <div class="stat-card"><label>THIS MONTH'S SALES</label><span>${rupees(s.month_sales)}</span></div>
    <div class="stat-card"><label>TOTAL PRODUCTS</label><span>${s.total_products}</span></div>`;
  document.getElementById("topProducts").innerHTML = s.top_products.length
    ? s.top_products.map(p => `<div class="glance-row"><span>${escapeHtml(p.name)}</span>
        <span>${p.quantity} sold · <strong>${rupees(p.amount)}</strong></span></div>`).join("")
    : '<p class="empty">No sales yet. Generate your first bill!</p>';
  document.getElementById("lowStock").innerHTML = s.low_stock.length
    ? s.low_stock.map(p => `<div class="glance-row"><span>${escapeHtml(p.name)}</span>
        <strong class="stock-low">${p.stock} left</strong></div>`).join("")
    : '<p class="empty">All products have good stock. ✅</p>';
}

function renderAll() {
  renderProducts();
  renderCart();
  renderProductTable();
  renderBills();
  renderDashboard();
}
loadData();
