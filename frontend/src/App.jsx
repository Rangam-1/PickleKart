import React, { useEffect, useMemo, useState } from "react";
import {
  ShoppingBag, ShoppingCart, User, LogOut, Search, Menu, X,
  Plus, Minus, Trash2, Package, LayoutDashboard, Boxes,
  ClipboardList, RefreshCw, MapPin, CheckCircle, AlertCircle,
  Leaf, ShieldCheck, ArrowRight, Store
} from "lucide-react";

const API = import.meta.env.VITE_API_URL ?? `${window.location.protocol}//${window.location.hostname}:8000`;
const money = value => `₹${Number(value || 0).toFixed(2)}`;

async function api(path, options = {}, token = "") {
  const headers = { ...(options.body ? { "Content-Type": "application/json" } : {}), ...(options.headers || {}) };
  if (token) headers.Authorization = `Bearer ${token}`;
  const response = await fetch(`${API}${path}`, { ...options, headers });
  const text = await response.text();
  let data = {};
  try { data = text ? JSON.parse(text) : {}; } catch { data = { detail: text }; }
  if (!response.ok) {
    throw new Error(data.detail || data.message || `Request failed (${response.status})`);
  }
  return data;
}

function App() {
  const [token, setToken] = useState(localStorage.getItem("pickle_token") || "");
  const [user, setUser] = useState(null);
  const [products, setProducts] = useState([]);
  const [categories, setCategories] = useState([]);
  const [cart, setCart] = useState(null);
  const [orders, setOrders] = useState([]);
  const [selectedOrder, setSelectedOrder] = useState(null);
  const [addresses, setAddresses] = useState([]);
  const [dashboard, setDashboard] = useState(null);
  const [adminProducts, setAdminProducts] = useState([]);
  const [adminOrders, setAdminOrders] = useState([]);
  const [inventory, setInventory] = useState([]);
  const [page, setPage] = useState("shop");
  const [adminTab, setAdminTab] = useState("overview");
  const [category, setCategory] = useState("All");
  const [search, setSearch] = useState("");
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [mobileMenu, setMobileMenu] = useState(false);
  const [addressForm, setAddressForm] = useState({
    full_name: "", phone: "", address_line: "", city: "", state: "", postal_code: ""
  });
  const [selectedAddress, setSelectedAddress] = useState("");
  const [productForm, setProductForm] = useState({
    category_id: "", name: "", sku: "", description: "",
    price: "", weight: "500g", image_url: ""
  });

  const isAdmin = user?.role === "ADMIN";

  function notify(text, isError = false) {
    setMessage(isError ? "" : text);
    setError(isError ? text : "");
    window.setTimeout(() => { setMessage(""); setError(""); }, 4500);
  }

  async function loadPublic() {
    try {
      const [p, c] = await Promise.all([
        api("/api/products/"),
        api("/api/categories/")
      ]);
      setProducts(Array.isArray(p) ? p : p.products || []);
      setCategories(Array.isArray(c) ? c : c.categories || []);
    } catch (e) { notify(e.message, true); }
  }

  async function loadProfile(currentToken = token) {
    if (!currentToken) return;
    try {
      const profile = await api("/api/users/me", {}, currentToken);
      setUser(profile);
    } catch {
      localStorage.removeItem("pickle_token");
      setToken("");
      setUser(null);
    }
  }

  async function loadCustomerData() {
    if (!token || !user) return;
    try {
      const [c, a, o] = await Promise.all([
        api("/api/cart/", {}, token),
        api("/api/addresses/", {}, token),
        api("/api/orders/", {}, token)
      ]);
      setCart(c);
      setAddresses(Array.isArray(a) ? a : a.addresses || []);
      setOrders(Array.isArray(o) ? o : o.orders || []);
    } catch (e) { notify(e.message, true); }
  }

  async function loadAdmin() {
    if (!token || !isAdmin) return;
    try {
      const [d, p, o, i] = await Promise.all([
        api("/api/admin/dashboard", {}, token),
        api("/api/admin/products", {}, token),
        api("/api/admin/orders", {}, token),
        api("/api/admin/inventory", {}, token)
      ]);
      setDashboard(d);
      setAdminProducts(p.products || p);
      setAdminOrders(o.orders || o);
      setInventory(i.inventory || i);
    } catch (e) { notify(e.message, true); }
  }

  useEffect(() => { loadPublic(); }, []);
  useEffect(() => {
    if (token) loadProfile(token);
    else setUser(null);
  }, [token]);
  useEffect(() => { if (user) loadCustomerData(); }, [user]);
  useEffect(() => { if (isAdmin) loadAdmin(); }, [user, adminTab]);

  const cartItems = useMemo(() => {
    if (Array.isArray(cart)) return cart;
    return cart?.items || cart?.cart_items || [];
  }, [cart]);
  const cartCount = cartItems.reduce((sum, item) => sum + Number(item.quantity || 0), 0);
  const cartTotal = cartItems.reduce((sum, item) => sum + Number(item.subtotal ?? (item.quantity * item.unit_price) ?? 0), 0);

  const visibleProducts = products.filter(p => {
    const matchCategory = category === "All" || p.category === category || String(p.category_id) === category;
    const q = search.toLowerCase();
    const matchSearch = !q || `${p.name} ${p.description} ${p.category}`.toLowerCase().includes(q);
    return matchCategory && matchSearch && p.is_active !== 0;
  });

  async function login(email, password) {
    setBusy(true);
    try {
      const result = await api("/api/auth/login", {
        method: "POST", body: JSON.stringify({ email, password })
      });
      if (!result.access_token) throw new Error("Login response did not contain an access token.");
      localStorage.setItem("pickle_token", result.access_token);
      setToken(result.access_token);
      notify("Login successful.");
      setPage("shop");
    } catch (e) { notify(e.message, true); }
    finally { setBusy(false); }
  }

  async function register(name, email, password, phone) {
    setBusy(true);
    try {
      await api("/api/auth/register", {
        method: "POST",
        body: JSON.stringify({ name, email, password, phone })
      });
      notify("Account created. Please log in.");
      setPage("login");
    } catch (e) { notify(e.message, true); }
    finally { setBusy(false); }
  }

  function logout() {
    localStorage.removeItem("pickle_token");
    setToken(""); setUser(null); setCart(null);
    setPage("shop"); notify("You have been logged out.");
  }

  async function addToCart(productId) {
    if (!token) { setPage("login"); notify("Please log in to add items to your cart."); return; }
    try {
      await api("/api/cart/items", {
        method: "POST",
        body: JSON.stringify({ product_id: productId, quantity: 1 })
      }, token);
      const c = await api("/api/cart/", {}, token);
      setCart(c); notify("Added to cart.");
    } catch (e) { notify(e.message, true); }
  }

  async function updateCartItem(itemId, quantity) {
    try {
      if (quantity <= 0) {
        await api(`/api/cart/items/${itemId}`, { method: "DELETE" }, token);
      } else {
        await api(`/api/cart/items/${itemId}`, {
          method: "PUT", body: JSON.stringify({ quantity })
        }, token);
      }
      setCart(await api("/api/cart/", {}, token));
    } catch (e) { notify(e.message, true); }
  }

  async function saveAddress(e) {
    e.preventDefault();
    try {
      await api("/api/addresses/", {
        method: "POST", body: JSON.stringify(addressForm)
      }, token);
      const a = await api("/api/addresses/", {}, token);
      const list = Array.isArray(a) ? a : a.addresses || [];
      setAddresses(list);
      if (list.length) setSelectedAddress(String(list[list.length - 1].id));
      setAddressForm({ full_name: "", phone: "", address_line: "", city: "", state: "", postal_code: "" });
      notify("Delivery address saved.");
    } catch (e2) { notify(e2.message, true); }
  }

  async function checkout() {
    if (!selectedAddress) { notify("Please select or add a delivery address.", true); return; }
    try {
      await api("/api/orders/checkout", {
        method: "POST", body: JSON.stringify({ address_id: Number(selectedAddress) })
      }, token);
      setCart(await api("/api/cart/", {}, token));
      setOrders(await api("/api/orders/", {}, token));
      notify("Order placed successfully!");
      setPage("orders");
    } catch (e) { notify(e.message, true); }
  }

  async function openOrderDetails(orderId) {
    setBusy(true);
    try {
      const result = await api(`/api/orders/${orderId}`, {}, token);
      setSelectedOrder(result);
    } catch (e) {
      notify(e.message, true);
    } finally {
      setBusy(false);
    }
  }

  async function createProduct(e) {
    e.preventDefault();
    try {
      const payload = {
        ...productForm,
        category_id: Number(productForm.category_id),
        price: Number(productForm.price)
      };
      await api("/api/admin/products", {
        method: "POST", body: JSON.stringify(payload)
      }, token);
      setProductForm({ category_id: "", name: "", sku: "", description: "", price: "", weight: "500g", image_url: "" });
      await loadAdmin(); await loadPublic();
      notify("Product created.");
    } catch (e2) { notify(e2.message, true); }
  }

  async function deactivateProduct(id) {
    if (!confirm("Deactivate this product?")) return;
    try {
      await api(`/api/admin/products/${id}`, { method: "DELETE" }, token);
      await loadAdmin(); await loadPublic(); notify("Product deactivated.");
    } catch (e) { notify(e.message, true); }
  }

  async function changeInventory(productId, current) {
    const value = prompt("Enter new stock quantity:", current);
    if (value === null || value.trim() === "" || !Number.isFinite(Number(value)) || Number(value) < 0) return;
    try {
      await api(`/api/admin/inventory/${productId}`, {
        method: "PUT", body: JSON.stringify({ stock_quantity: Number(value) })
      }, token);
      await loadAdmin(); notify("Inventory updated.");
    } catch (e) { notify(e.message, true); }
  }

  async function changeOrderStatus(orderId, status) {
    try {
      await api(`/api/admin/orders/${orderId}/status`, {
        method: "PUT", body: JSON.stringify({ order_status: status })
      }, token);
      await loadAdmin(); notify("Order status updated.");
    } catch (e) { notify(e.message, true); }
  }

  return (
    <div className="app">
      <div className="announcement">Authentic homemade Andhra pickles · Freshness packed with every jar</div>
      <header className="header">
        <button className="brand" onClick={() => setPage("shop")}>
          <span className="brand-icon"><Leaf size={24}/></span>
          <span><strong>PickleKart</strong><small>Andhra's traditional taste</small></span>
        </button>
        <button className="mobile-toggle" onClick={() => setMobileMenu(!mobileMenu)}>{mobileMenu ? <X/> : <Menu/>}</button>
        <nav className={mobileMenu ? "nav open" : "nav"}>
          <button className={page === "shop" ? "nav-active" : ""} onClick={() => {setPage("shop");setMobileMenu(false);}}>Shop</button>
          {token && <button onClick={() => {setPage("orders");setMobileMenu(false);}}>My Orders</button>}
          {isAdmin && <button onClick={() => {setPage("admin");setMobileMenu(false);}}>Admin</button>}
        </nav>
        <div className="header-actions">
          <button className="icon-button" title="Cart" onClick={() => setPage("cart")}><ShoppingCart/><span className="cart-count">{cartCount}</span></button>
          {user ? (
            <>
              <span className="welcome">Hi, {user.name?.split(" ")[0] || "there"}</span>
              <button className="outline-button" onClick={logout}><LogOut size={16}/> Logout</button>
            </>
          ) : <button className="primary-button small" onClick={() => setPage("login")}><User size={16}/> Login</button>}
        </div>
      </header>

      {(message || error) && <div className={error ? "toast error" : "toast"}><span>{error ? <AlertCircle size={18}/> : <CheckCircle size={18}/>}</span>{error || message}<button onClick={() => {setMessage("");setError("");}}><X size={16}/></button></div>}

      <main>
        {page === "shop" && (
          <>
            <section className="hero">
              <div className="hero-content">
                <span className="eyebrow"><Leaf size={15}/> MADE WITH TRADITION</span>
                <h1>A little jar of<br/><em>Andhra happiness.</em></h1>
                <p>Bold flavours, traditional recipes, and the taste of home in every spoonful.</p>
                <button className="hero-button" onClick={() => document.getElementById("products")?.scrollIntoView({behavior:"smooth"})}>Explore our pickles <ArrowRight size={18}/></button>
                <div className="hero-points"><span><ShieldCheck/> Quality ingredients</span><span><Package/> Carefully packed</span></div>
              </div>
              <div className="hero-art">
                <div className="hero-circle"></div>
                <div className="jar jar-one"><span>ANDHRA<br/>AVAKAYA</span></div>
                <div className="jar jar-two"><span>HOMEMADE<br/>GONGURA</span></div>
                <div className="hero-leaf leaf-one">✦</div><div className="hero-leaf leaf-two">✿</div>
              </div>
            </section>
            <section className="benefits">
              <div><Leaf/><span><b>Traditional recipes</b><small>Authentic Andhra flavours</small></span></div>
              <div><ShieldCheck/><span><b>Quality ingredients</b><small>Made with care</small></span></div>
              <div><Package/><span><b>Freshly packed</b><small>Sealed for freshness</small></span></div>
              <div><Store/><span><b>Made for your table</b><small>A taste of home</small></span></div>
            </section>
            <section className="products-section" id="products">
              <div className="section-heading"><div><span className="eyebrow">OUR COLLECTION</span><h2>Find your favourite flavour</h2><p>Every jar tells a story of tradition.</p></div><div className="search-box"><Search size={18}/><input value={search} onChange={e=>setSearch(e.target.value)} placeholder="Search pickles..."/></div></div>
              <div className="category-row">
                {["All", ...categories.map(c => c.name)].map(name=><button key={name} className={category===name?"category-active":""} onClick={()=>setCategory(name)}>{name}</button>)}
              </div>
              <div className="product-grid">
                {visibleProducts.map((p, index)=><article className="product-card" key={p.id}>
                  <div className={`product-image image-${index%6}`}>
                    <img src={p.image_url || `https://placehold.co/500x400?text=${encodeURIComponent(p.name)}`} alt={p.name} onError={e=>{e.currentTarget.src="https://placehold.co/500x400?text=PickleKart";}}/>
                    <span className="product-tag">{p.weight || "Homemade"}</span>
                  </div>
                  <div className="product-info">
                    <small>{p.category || "Andhra Special"}</small>
                    <h3>{p.name}</h3>
                    <p>{p.description || "Traditional homemade Andhra pickle."}</p>
                    <div className="product-bottom"><div><strong>{money(p.price)}</strong><small>{Number(p.stock_quantity ?? 0)>0 ? "In stock" : "Check availability"}</small></div><button className="add-button" onClick={()=>addToCart(p.id)}><Plus size={17}/> Add</button></div>
                  </div>
                </article>)}
                {!visibleProducts.length && <div className="empty-state">No products found. Try another search.</div>}
              </div>
            </section>
            <section className="story-strip"><div><span className="eyebrow">FROM OUR KITCHEN TO YOURS</span><h2>Good food brings<br/>everyone together.</h2><p>Discover the bold, spicy and tangy flavours that make Andhra pickles special.</p></div><div className="story-stamp">MADE WITH<br/><b>LOVE</b><br/>♥</div></section>
          </>
        )}

        {(page === "login" || page === "register") && <AuthPage mode={page} busy={busy} onLogin={login} onRegister={register} onMode={setPage}/>}
        {page === "cart" && <section className="content-page"><PageTitle eyebrow="YOUR BASKET" title="Shopping cart" subtitle="Review your selected pickles."/>
          {!token ? <div className="empty-state"><p>Please log in to view your cart.</p><button className="primary-button" onClick={()=>setPage("login")}>Login</button></div> :
          cartItems.length===0 ? <div className="empty-state"><ShoppingBag size={42}/><h3>Your cart is empty</h3><p>Discover your next favourite pickle.</p><button className="primary-button" onClick={()=>setPage("shop")}>Continue shopping</button></div> :
          <div className="cart-layout"><div className="cart-list">{cartItems.map(item=><div className="cart-item" key={item.id}><div className="mini-jar">🥫</div><div className="cart-item-info"><b>{item.product_name || item.name}</b><small>{money(item.unit_price)} each</small><div className="quantity"><button onClick={()=>updateCartItem(item.id,Number(item.quantity)-1)}><Minus size={14}/></button><span>{item.quantity}</span><button onClick={()=>updateCartItem(item.id,Number(item.quantity)+1)}><Plus size={14}/></button></div></div><strong>{money(item.subtotal ?? item.quantity*item.unit_price)}</strong><button className="remove-button" onClick={()=>updateCartItem(item.id,0)}><Trash2 size={17}/></button></div>)}</div><aside className="summary-card"><h3>Order summary</h3><div><span>Items ({cartCount})</span><b>{money(cartTotal)}</b></div><div><span>Delivery</span><b>Calculated at checkout</b></div><hr/><div className="summary-total"><span>Subtotal</span><strong>{money(cartTotal)}</strong></div><button className="primary-button full" onClick={()=>setPage("checkout")}>Proceed to checkout <ArrowRight size={17}/></button></aside></div>}
        </section>}
        {page === "checkout" && <section className="content-page"><PageTitle eyebrow="ALMOST THERE" title="Delivery details" subtitle="Where should we deliver your order?"/>
          {!token ? <p>Please log in first.</p> : <div className="checkout-layout"><div className="form-card"><h3>Saved addresses</h3>{addresses.map(a=><label className="address-option" key={a.id}><input type="radio" name="address" checked={selectedAddress===String(a.id)} onChange={()=>setSelectedAddress(String(a.id))}/><span><b>{a.full_name}</b><small>{a.address_line}, {a.city}, {a.state} - {a.postal_code}</small><small>{a.phone}</small></span></label>)}<h3 className="form-subtitle">Add a new address</h3><form onSubmit={saveAddress} className="form-grid">{Object.keys(addressForm).map(key=><label className={key==="address_line"?"wide":""} key={key}>{key.replaceAll("_"," ")}<input required value={addressForm[key]} onChange={e=>setAddressForm({...addressForm,[key]:e.target.value})}/></label>)}<button className="primary-button" type="submit">Save address</button></form></div><aside className="summary-card"><h3>Order total</h3><div><span>Items ({cartCount})</span><b>{money(cartTotal)}</b></div><hr/><div className="summary-total"><span>Total</span><strong>{money(cartTotal)}</strong></div><p className="muted-note">Payment is simulated in this learning project.</p><button className="primary-button full" disabled={!cartItems.length} onClick={checkout}>Place order <ArrowRight size={17}/></button></aside></div>}
        </section>}
        {page === "orders" && <section className="content-page">
          {!selectedOrder ? <>
            <PageTitle eyebrow="YOUR PICKLEKART" title="My orders" subtitle="Track your pickle orders."/>
            {!token ? <button className="primary-button" onClick={()=>setPage("login")}>Login to view orders</button> :
            orders.length===0 ? <div className="empty-state"><Package size={42}/><h3>No orders yet</h3><button className="primary-button" onClick={()=>setPage("shop")}>Explore pickles</button></div> :
            <div className="orders-list">{orders.map(o=>
              <article className="order-card clickable-order" key={o.id}
                onClick={()=>openOrderDetails(o.id)} role="button" tabIndex={0}
                onKeyDown={e=>{if(e.key==="Enter"||e.key===" "){e.preventDefault();openOrderDetails(o.id);}}}>
                <div className="order-head"><div><small>ORDER #{o.id}</small><b>{new Date(o.created_at).toLocaleString()}</b></div>
                  <span className={`status status-${String(o.order_status).toLowerCase()}`}>{o.order_status}</span></div>
                <div className="order-details"><span>{o.order_items?.length || o.items?.length || "View items"}</span>
                  <b>{money(o.total_amount)}</b><span>Payment: {o.payment_status}</span></div>
                <div className="order-open-hint">View order details →</div>
              </article>)}</div>}
          </> : <>
            <button className="outline-button order-back" onClick={()=>setSelectedOrder(null)}>← Back to My Orders</button>
            <PageTitle eyebrow="ORDER DETAILS" title={`Order #${selectedOrder.order.id}`} subtitle={new Date(selectedOrder.order.created_at).toLocaleString()}/>
            <div className="order-detail-layout">
              <div className="form-card">
                <h3>Items ordered</h3>
                {(selectedOrder.items || []).map((item,index)=><div className="detail-item" key={`${item.product_id}-${index}`}>
                  <div><b>{item.product_name}</b><small>Quantity: {item.quantity} × {money(item.unit_price)}</small></div>
                  <strong>{money(item.subtotal)}</strong>
                </div>)}
                <div className="detail-total"><span>Order total</span><strong>{money(selectedOrder.order.total_amount)}</strong></div>
              </div>
              <div className="form-card">
                <h3>Order status</h3>
                <p><span className={`status status-${String(selectedOrder.order.order_status).toLowerCase()}`}>{selectedOrder.order.order_status}</span></p>
                <p className="detail-label">Payment status</p><b>{selectedOrder.order.payment_status}</b>
                <h3 className="detail-address-title">Delivery address</h3>
                {selectedOrder.address ? <>
                  <b>{selectedOrder.address.full_name}</b>
                  <p className="muted-note">{selectedOrder.address.address_line}, {selectedOrder.address.city}, {selectedOrder.address.state} - {selectedOrder.address.postal_code}</p>
                  <p className="muted-note">Phone: {selectedOrder.address.phone}</p>
                </> : <p className="muted-note">Address details unavailable.</p>}
              </div>
            </div>
          </>}
        </section>}
        {page === "admin" && <section className="content-page admin-page"><PageTitle eyebrow="PICKLEKART CONTROL CENTER" title="Admin dashboard" subtitle="Manage your store operations."/>
          {!isAdmin ? <div className="empty-state"><ShieldCheck size={42}/><h3>Administrator access required</h3><p>Log in using an account with the ADMIN role.</p><button className="primary-button" onClick={()=>setPage("login")}>Login</button></div> :
          <>
            <div className="admin-tabs">{[["overview","Overview",LayoutDashboard],["products","Products",Package],["inventory","Inventory",Boxes],["orders","Orders",ClipboardList]].map(([id,label,Icon])=><button key={id} className={adminTab===id?"tab-active":""} onClick={()=>setAdminTab(id)}><Icon size={17}/>{label}</button>)}<button className="refresh-button" onClick={loadAdmin}><RefreshCw size={16}/> Refresh</button></div>
            {adminTab==="overview" && <><div className="stats-grid"><Stat label="Customers" value={dashboard?.customers ?? 0}/><Stat label="Active products" value={dashboard?.active_products ?? 0}/><Stat label="Total orders" value={dashboard?.total_orders ?? 0}/><Stat label="Total revenue" value={money(dashboard?.total_revenue)}/></div><div className="admin-welcome"><h3>Welcome to PickleKart Admin</h3><p>Use the tabs above to manage products, update stock, and process customer orders.</p></div></>}
            {adminTab==="products" && <div className="admin-columns"><div className="form-card"><h3>Add a product</h3><form className="form-grid" onSubmit={createProduct}>
              <label className="wide">Product name<input required value={productForm.name} onChange={e=>setProductForm({...productForm,name:e.target.value})}/></label>
              <label>SKU<input required value={productForm.sku} onChange={e=>setProductForm({...productForm,sku:e.target.value})}/></label>
              <label>Category<select required value={productForm.category_id} onChange={e=>setProductForm({...productForm,category_id:e.target.value})}><option value="">Select category</option>{categories.map(c=><option key={c.id} value={c.id}>{c.name}</option>)}</select></label>
              <label>Price<input required type="number" min="0" step="0.01" value={productForm.price} onChange={e=>setProductForm({...productForm,price:e.target.value})}/></label>
              <label>Weight<input value={productForm.weight} onChange={e=>setProductForm({...productForm,weight:e.target.value})}/></label>
              <label className="wide">Description<textarea value={productForm.description} onChange={e=>setProductForm({...productForm,description:e.target.value})}/></label>
              <label className="wide">Image URL<input value={productForm.image_url} onChange={e=>setProductForm({...productForm,image_url:e.target.value})}/></label>
              <button className="primary-button" type="submit">Create product</button>
            </form></div><div className="admin-table-wrap"><h3>Product catalogue</h3><table><thead><tr><th>Product</th><th>Price</th><th>Stock</th><th>Action</th></tr></thead><tbody>{adminProducts.map(p=><tr key={p.id}><td><b>{p.name}</b><small>{p.sku}</small></td><td>{money(p.price)}</td><td>{p.stock_quantity ?? "—"}</td><td><button className="text-danger" onClick={()=>deactivateProduct(p.id)}>Deactivate</button></td></tr>)}</tbody></table></div></div>}
            {adminTab==="inventory" && <div className="admin-table-wrap"><h3>Inventory management</h3><table><thead><tr><th>Product</th><th>SKU</th><th>Available stock</th><th>Action</th></tr></thead><tbody>{inventory.map((item,i)=><tr key={item.product_id || item.id || i}><td>{item.product_name || item.name || item.product?.name || `Product ${item.product_id}`}</td><td>{item.sku || "—"}</td><td>{item.stock_quantity}</td><td><button className="outline-button" onClick={()=>changeInventory(item.product_id || item.id,item.stock_quantity)}>Update stock</button></td></tr>)}</tbody></table></div>}
            {adminTab==="orders" && <div className="admin-table-wrap"><h3>Customer orders</h3><table><thead><tr><th>Order</th><th>Customer</th><th>Total</th><th>Status</th><th>Update status</th></tr></thead><tbody>{adminOrders.map(o=><tr key={o.id}><td>#{o.id}<small>{o.created_at ? new Date(o.created_at).toLocaleDateString() : ""}</small></td><td>{o.user_name || o.customer_name || o.user?.name || `User ${o.user_id}`}</td><td>{money(o.total_amount)}</td><td><span className="status">{o.order_status}</span></td><td><select value={o.order_status} onChange={e=>changeOrderStatus(o.id,e.target.value)}><option>PENDING</option><option>CONFIRMED</option><option>SHIPPED</option><option>DELIVERED</option><option>CANCELLED</option></select></td></tr>)}</tbody></table>{!adminOrders.length && <p className="muted-note">No orders found.</p>}</div>}
          </>}
        </section>}
      </main>
      <footer className="footer"><div className="footer-brand"><Leaf/><b>PickleKart</b></div><p>Traditional Andhra flavours, delivered with care.</p><small>© 2026 PickleKart · Learning project</small></footer>
    </div>
  );
}

function PageTitle({eyebrow,title,subtitle}) {
  return <div className="page-title"><span className="eyebrow">{eyebrow}</span><h1>{title}</h1><p>{subtitle}</p></div>;
}
function Stat({label,value}) {
  return <div className="stat-card"><span>{label}</span><strong>{value}</strong></div>;
}
function AuthPage({mode,busy,onLogin,onRegister,onMode}) {
  const [name,setName]=useState(""); const [email,setEmail]=useState("");
  const [password,setPassword]=useState(""); const [phone,setPhone]=useState("");
  const register=mode==="register";
  function submit(e) {
    e.preventDefault();
    if(register) onRegister(name,email,password,phone);
    else onLogin(email,password);
  }
  return <section className="auth-wrap"><div className="auth-decoration"><Leaf size={42}/><h2>A taste of home<br/>is just a jar away.</h2><p>Welcome to PickleKart, where every pickle is packed with tradition.</p></div><div className="auth-card"><span className="eyebrow">{register?"JOIN PICKLEKART":"WELCOME BACK"}</span><h1>{register?"Create your account":"Login to your account"}</h1><p>{register?"Create an account to start shopping.":"Sign in to continue your pickle journey."}</p><form onSubmit={submit}>
    {register && <label>Full name<input required value={name} onChange={e=>setName(e.target.value)} placeholder="Your name"/></label>}
    <label>Email address<input required type="email" value={email} onChange={e=>setEmail(e.target.value)} placeholder="you@example.com"/></label>
    {register && <label>Phone number<input required value={phone} onChange={e=>setPhone(e.target.value)} placeholder="Phone number"/></label>}
    <label>Password<input required type="password" minLength="8" value={password} onChange={e=>setPassword(e.target.value)} placeholder="Enter password"/></label>
    <button className="primary-button full" disabled={busy}>{busy?"Please wait...":register?"Create account":"Login"} <ArrowRight size={17}/></button>
  </form><div className="auth-switch">{register?"Already have an account?":"New to PickleKart?"} <button onClick={()=>onMode(register?"login":"register")}>{register?"Login":"Create an account"}</button></div></div></section>;
}

export default App;
