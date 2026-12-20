import streamlit as st
import requests

# --------------------------------
# PAGE CONFIGURATION
# --------------------------------

st.set_page_config(page_title="Industrial SpareLink AI", page_icon="⚙️", layout="wide")

API_URL = "https://industrial-sparelink-ai-1.onrender.com"

# --------------------------------
# CUSTOM CSS
# --------------------------------

st.markdown(
    """
<style>

.main {
    background-color: #f5f7fa;
}

.header {
    padding: 25px;
    background-color: #142b45;
    border-radius: 12px;
    color: white;
    margin-bottom: 25px;
}

.header h1 {
    color: white;
    font-size: 35px;
}

.header p {
    color: #d6e2f0;
    font-size: 16px;
}

.result-card {
    background-color: white;
    padding: 22px;
    border-radius: 12px;
    border: 1px solid #e1e5eb;
    margin-bottom: 15px;
}

.result-card h3 {
    color: #142b45;
}

.metric-box {
    background-color: #e9f3ff;
    padding: 15px;
    border-radius: 10px;
    text-align: center;
}

</style>
""",
    unsafe_allow_html=True,
)


# --------------------------------
# HEADER
# --------------------------------

st.markdown(
    """
<div class="header">

<h1>⚙️ Industrial SpareLink AI</h1>

<p>
Intelligent Industrial Spare Parts Discovery Platform
</p>

<p>
Find available spare parts. Discover suppliers.
Reduce industrial downtime.
</p>

</div>
""",
    unsafe_allow_html=True,
)

# --------------------------------
# SIDEBAR
# --------------------------------

st.sidebar.title("Navigation")

page = st.sidebar.radio(
    "Select Module", ["Home", "Find Spare Parts", "Supplier Portal", "View Inventory"]
)

# --------------------------------
# HOME PAGE
# --------------------------------

if page == "Home":

    st.title("Welcome to SpareLink AI")

    st.write(
        "A smarter way to discover industrial spare parts " "from nearby suppliers."
    )

    col1, col2, col3 = st.columns(3)

    with col1:
        st.info("🔍 Intelligent Search")

    with col2:
        st.info("🏭 Supplier Discovery")

    with col3:
        st.info("⚡ Reduce Downtime")

    st.divider()

    st.subheader("How SpareLink AI Works")

    st.markdown("""
    1. Factory enters the required spare part.
    2. AI-powered matching engine searches available inventory.
    3. Relevant suppliers are identified.
    4. Factory compares availability and pricing.
    5. Factory can contact the supplier.
    """)


# --------------------------------
# SPARE PART SEARCH
# --------------------------------

elif page == "Find Spare Parts":

    st.title("🔍 Find Industrial Spare Parts")

    st.write("Search for spare parts using their name, " "model number or description.")

    query = st.text_input(
        "What spare part are you looking for?",
        placeholder="Example: Deep Groove Ball Bearing 6205",
    )

    search_button = st.button(
        "Search Inventory", type="primary", use_container_width=True
    )

    if search_button:

        if not query.strip():

            st.warning("Please enter a spare-part name.")

        else:

            with st.spinner("Searching supplier inventory..."):

                try:

                    response = requests.get(
                        f"{API_URL}/search", params={"query": query}, timeout=15
                    )

                    response.raise_for_status()

                    data = response.json()

                    results = data["results"]

                    st.divider()

                    st.subheader("Search Results")

                    st.write(f"Found {data['total_matches']} matching spare parts.")

                    if not results:

                        st.warning("No matching spare parts found.")

                    for part in results:

                        st.markdown(
                            f"""
                            <div class="result-card">

                            <h3>⚙️ {part['part_name']}</h3>

                            <b>Part Number:</b> {part['part_number']}<br>

                            <b>Supplier:</b> {part['supplier']}<br>

                            <b>Location:</b> {part['location']}<br>

                            <b>Available Quantity:</b> {part['quantity']}<br>

                            <b>Price:</b> ₹{part['price']}

                            </div>
                            """,
                            unsafe_allow_html=True,
                        )

                        st.progress(
                            min(max(int(part["similarity_score"]), 0), 100),
                            text=f"Text Similarity: {part['similarity_score']}%",
                        )

                except requests.exceptions.ConnectionError:

                    st.error(
                        "Cannot connect to the backend. "
                        "Please ensure FastAPI is running."
                    )

                except requests.exceptions.RequestException as error:

                    st.error(f"API Error: {error}")

                except (KeyError, ValueError):

                    st.error("Unexpected response received from the backend.")

# --------------------------------
# SUPPLIER PORTAL
# --------------------------------


elif page == "Supplier Portal":

    st.header("Supplier Portal")
    st.write("Register your business and manage your spare-part inventory.")

    # Fetch registered suppliers
    try:
        response = requests.get(f"{API_URL}/suppliers")
        suppliers = response.json() if response.status_code == 200 else []
    except requests.exceptions.RequestException:
        suppliers = []
        st.error(
            "Cannot connect to the backend. Please check whether FastAPI is running."
        )

    # --------------------------------
    # 1. REGISTER A NEW SUPPLIER
    # --------------------------------

    st.subheader("Register Your Business")

    with st.form("supplier_registration_form"):

        supplier_name = st.text_input("Business Name")
        location = st.text_input("Location")
        email = st.text_input("Email")
        phone = st.text_input("Phone Number")

        register_button = st.form_submit_button("Register Supplier")

        if register_button:

            supplier_data = {
                "name": supplier_name,
                "location": location,
                "email": email,
                "phone": phone,
            }

            if not supplier_name or not location or not email:
                st.warning("Please fill in all required fields.")

            else:
                response = requests.post(f"{API_URL}/suppliers", json=supplier_data)

                if response.status_code == 200:
                    new_supplier = response.json()
                    st.session_state["selected_supplier_id"] = new_supplier["id"]
                    st.success("Supplier registered successfully!")
                    st.rerun()

                else:
                    st.error(response.json().get("detail", "Registration failed."))

    st.divider()

    # --------------------------------
    # 2. SELECT AN EXISTING SUPPLIER
    # --------------------------------

    st.subheader("Manage Spare-Part Inventory")

    if suppliers:

        supplier_options = {supplier["id"]: supplier for supplier in suppliers}

        supplier_ids = list(supplier_options.keys())

        saved_id = st.session_state.get("selected_supplier_id")

        default_index = supplier_ids.index(saved_id) if saved_id in supplier_ids else 0

        selected_supplier_id = st.selectbox(
            "Select Your Business",
            options=supplier_ids,
            index=default_index,
            format_func=lambda supplier_id: f'{supplier_options[supplier_id]["name"]} '
            f'({supplier_options[supplier_id]["location"]})',
        )

        st.session_state["selected_supplier_id"] = selected_supplier_id

        selected_supplier = supplier_options[selected_supplier_id]

        st.info(
            f'Adding inventory for: {selected_supplier["name"]} '
            f"| Supplier ID: {selected_supplier_id}"
        )

        # --------------------------------
        # 3. ADD MULTIPLE SPARE PARTS
        # --------------------------------

        with st.form("add_spare_part_form", clear_on_submit=True):

            part_name = st.text_input("Spare Part Name")
            part_number = st.text_input("Part Number")
            category = st.text_input("Category")
            description = st.text_area("Description")

            uploaded_image = st.file_uploader(
                "Upload Spare Part Image", type=["jpg", "jpeg", "png", "webp"]
            )

            quantity = st.number_input("Available Quantity", min_value=0, step=1)

            price = st.number_input("Price per Unit (₹)", min_value=0.0, step=10.0)

            add_part_button = st.form_submit_button("Add Spare Part / Add Another")

        if add_part_button:
            image_path = None

            try:
                if uploaded_image is not None:
                    files = {
                        "file": (
                            uploaded_image.name,
                            uploaded_image.getvalue(),
                            uploaded_image.type,
                        )
                    }
                    upload_response = requests.post(
                        f"{API_URL}/upload-image",
                        files=files,
                        timeout=30,
                    )
                    upload_response.raise_for_status()
                    image_path = upload_response.json()["image_path"]

                part_data = {
                    "name": part_name,
                    "part_number": part_number,
                    "category": category,
                    "description": description,
                    "quantity": quantity,
                    "price": price,
                    "supplier_id": selected_supplier_id,
                    "image_path": image_path,
                }

                response = requests.post(
                    f"{API_URL}/parts",
                    json=part_data,
                    timeout=15,
                )
                response.raise_for_status()

                st.success("Spare part added successfully!")
                if image_path:
                    st.success("Image uploaded successfully!")

            except requests.exceptions.RequestException as e:
                st.error(f"Unable to save spare part: {e}")

elif page == "View Inventory":

    st.title("📦 Available Spare Parts")
    st.write("Explore spare parts currently registered by suppliers.")

    if st.button("Refresh Inventory"):
        st.rerun()

    try:
        response = requests.get(
            "https://industrial-sparelink-ai-1.onrender.com/parts", timeout=30
        )
        st.write("API STATUS:", response.status_code)
        st.write("API DATA:", response.json())
        response.raise_for_status()
        parts = response.json()

        if parts:
            st.success(f"{len(parts)} inventory records found.")

            for part in parts:
                part_id = part["id"]

                with st.container(border=True):

                    st.subheader(f"⚙️ {part['name']}")

                    if part.get("image_path"):
                        raw_path = part["image_path"]
                        image_url = (
                            raw_path
                            if raw_path.startswith(("http://", "https://"))
                            else f"{API_URL}{raw_path}"
                        )
                        st.image(image_url, width=250)

                    col1, col2, col3 = st.columns(3)

                    col1.metric("Part Number", part["part_number"])
                    col2.metric("Quantity", part["quantity"])
                    col3.metric("Price", f"₹{part['price']}")

                    st.write(f"Category: {part.get('category') or 'Not specified'}")

                    st.write(
                        f"Description: {part.get('description') or 'Not available'}"
                    )

                    st.write(f"Supplier ID: {part['supplier_id']}")

                    st.divider()

                    confirm_key = f"confirm_delete_{part_id}"

                    if not st.session_state.get(confirm_key, False):

                        if st.button("🗑️ Delete Spare Part", key=f"delete_{part_id}"):
                            st.session_state[confirm_key] = True
                            st.rerun()

                    else:

                        st.warning(f"Are you sure you want to delete {part['name']}?")

                        col_a, col_b = st.columns(2)

                        if col_a.button("Yes, Delete", key=f"confirm_{part_id}"):
                            try:
                                delete_response = requests.delete(
                                    f"{API_URL}/parts/{part_id}", timeout=15
                                )

                                delete_response.raise_for_status()

                                st.session_state[confirm_key] = False
                                st.success("Spare part deleted successfully!")
                                st.rerun()

                            except requests.exceptions.RequestException as e:
                                st.error(f"Unable to delete spare part: {e}")

                        if col_b.button("Cancel", key=f"cancel_{part_id}"):
                            st.session_state[confirm_key] = False
                            st.rerun()

        else:
            st.info("No spare parts available yet.")

    except requests.exceptions.RequestException as e:
        st.error(f"Unable to retrieve inventory: {e}")

# --------------------------------
# FOOTER
# --------------------------------

st.divider()

st.caption("Industrial SpareLink AI | Intelligent Industrial Procurement")
