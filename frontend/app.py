import html
import os

import requests
import streamlit as st

# --------------------------------
# PAGE CONFIGURATION
# --------------------------------

st.set_page_config(page_title="Industrial SpareLink AI", page_icon="⚙️", layout="wide")

API_URL = (
    os.getenv("API_URL", "https://industrial-sparelink-ai-1.onrender.com")
    .strip()
    .rstrip("/")
)
REQUEST_TIMEOUT = 45
NO_CACHE_HEADERS = {"Cache-Control": "no-cache"}


def extract_api_error(response: requests.Response) -> str:
    """Return a readable error message from an API response without crashing."""
    try:
        payload = response.json()
        if isinstance(payload, dict) and payload.get("detail"):
            detail = payload["detail"]
            if isinstance(detail, list):
                return "; ".join(
                    item.get("msg", str(item)) if isinstance(item, dict) else str(item)
                    for item in detail
                )
            return str(detail)
    except ValueError:
        pass

    text = (response.text or "").strip()
    if text:
        return f"HTTP {response.status_code}: {text[:200]}"
    return f"HTTP {response.status_code}"


def format_price(price) -> str:
    if price is None:
        return "Not specified"
    return f"₹{price}"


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
        "Search Inventory", type="primary", width="stretch"
    )

    if search_button:

        if not query.strip():

            st.warning("Please enter a spare-part name.")

        else:

            with st.spinner("Searching supplier inventory..."):

                try:

                    response = requests.get(
                        f"{API_URL}/search",
                        params={"query": query.strip()},
                        headers=NO_CACHE_HEADERS,
                        timeout=REQUEST_TIMEOUT,
                    )

                    if not response.ok:
                        st.error(f"Search failed: {extract_api_error(response)}")
                    else:
                        data = response.json()
                        results = data["results"]

                        st.divider()

                        st.subheader("Search Results")

                        st.write(
                            f"Found {data['total_matches']} matching spare parts."
                        )

                        if not results:

                            st.warning("No matching spare parts found.")

                        for part in results:

                            st.markdown(
                                f"""
                                <div class="result-card">

                                <h3>⚙️ {html.escape(str(part['part_name']))}</h3>

                                <b>Part Number:</b> {html.escape(str(part['part_number']))}<br>

                                <b>Supplier:</b> {html.escape(str(part['supplier']))}<br>

                                <b>Location:</b> {html.escape(str(part['location']))}<br>

                                <b>Available Quantity:</b> {html.escape(str(part['quantity']))}<br>

                                <b>Price:</b> {html.escape(format_price(part.get('price')))}

                                </div>
                                """,
                                unsafe_allow_html=True,
                            )

                            st.progress(
                                min(max(int(part["similarity_score"]), 0), 100),
                                text=f"Text Similarity: {part['similarity_score']}%",
                            )

                except requests.exceptions.Timeout:

                    st.error(
                        "The backend took too long to respond (it may be waking up). "
                        "Please try again in a few seconds."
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
    suppliers = []
    suppliers_load_error = None
    try:
        response = requests.get(
            f"{API_URL}/suppliers",
            headers=NO_CACHE_HEADERS,
            timeout=REQUEST_TIMEOUT,
        )
        if response.ok:
            data = response.json()
            suppliers = data if isinstance(data, list) else []
        else:
            suppliers_load_error = (
                f"Unable to load suppliers: {extract_api_error(response)}"
            )
    except requests.exceptions.Timeout:
        suppliers_load_error = (
            "The backend took too long to respond (it may be waking up). "
            "Please refresh the page in a few seconds."
        )
    except requests.exceptions.RequestException:
        suppliers_load_error = (
            "Cannot connect to the backend. Please check whether FastAPI is running."
        )
    except ValueError:
        suppliers_load_error = "Unexpected response received while loading suppliers."

    if suppliers_load_error:
        st.error(suppliers_load_error)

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

            clean_name = supplier_name.strip()
            clean_location = location.strip()
            clean_email = email.strip()
            clean_phone = phone.strip()

            supplier_data = {
                "name": clean_name,
                "location": clean_location,
                "email": clean_email,
                "phone": clean_phone or None,
            }

            if not clean_name or not clean_location or not clean_email:
                st.warning("Please fill in all required fields.")

            else:
                try:
                    response = requests.post(
                        f"{API_URL}/suppliers",
                        json=supplier_data,
                        timeout=REQUEST_TIMEOUT,
                    )

                    if response.ok:
                        new_supplier = response.json()
                        st.session_state["selected_supplier_id"] = new_supplier["id"]
                        st.success("Supplier registered successfully!")
                        st.rerun()
                    else:
                        st.error(extract_api_error(response))
                except requests.exceptions.Timeout:
                    st.error(
                        "The backend took too long to respond while registering "
                        "the supplier. Please try again."
                    )
                except requests.exceptions.RequestException as e:
                    st.error(f"Unable to register supplier: {e}")
                except (KeyError, ValueError):
                    st.error("Unexpected response received from the backend.")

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
            clean_part_name = part_name.strip()
            clean_part_number = part_number.strip()

            if not clean_part_name or not clean_part_number:
                st.warning("Please enter both Spare Part Name and Part Number.")
            else:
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
                            timeout=REQUEST_TIMEOUT,
                        )
                        if not upload_response.ok:
                            st.error(
                                "Image upload failed (spare part was not saved): "
                                f"{extract_api_error(upload_response)}"
                            )
                            st.stop()
                        image_path = upload_response.json()["image_path"]

                    part_data = {
                        "name": clean_part_name,
                        "part_number": clean_part_number,
                        "category": category.strip() or None,
                        "description": description.strip() or None,
                        "quantity": int(quantity),
                        "price": float(price),
                        "supplier_id": selected_supplier_id,
                        "image_path": image_path,
                    }

                    response = requests.post(
                        f"{API_URL}/parts",
                        json=part_data,
                        timeout=REQUEST_TIMEOUT,
                    )
                    if not response.ok:
                        st.error(
                            f"Unable to save spare part: {extract_api_error(response)}"
                        )
                    else:
                        st.success("Spare part added successfully!")
                        if image_path:
                            st.success("Image uploaded successfully!")

                except requests.exceptions.Timeout:
                    st.error(
                        "The backend took too long to respond. "
                        "Please try again in a few seconds."
                    )
                except requests.exceptions.RequestException as e:
                    st.error(f"Unable to save spare part: {e}")
                except (KeyError, ValueError):
                    st.error("Unexpected response received from the backend.")

    elif not suppliers_load_error:
        st.info("Register a supplier above to start adding spare parts.")

elif page == "View Inventory":

    st.title("📦 Available Spare Parts")
    st.write("Explore spare parts currently registered by suppliers.")

    if st.button("Refresh Inventory"):
        st.rerun()

    try:
        response = requests.get(
            f"{API_URL}/parts",
            headers=NO_CACHE_HEADERS,
            timeout=REQUEST_TIMEOUT,
        )

        if not response.ok:
            st.error(f"Unable to retrieve inventory: {extract_api_error(response)}")
        else:
            parts = response.json()

            if not isinstance(parts, list):
                st.error("Unexpected inventory format received from the backend.")
            elif parts:
                st.success(f"{len(parts)} inventory records found.")

                for part in parts:
                    part_id = part["id"]

                    with st.container(border=True):

                        st.subheader(f"⚙️ {part['name']}")

                        if part.get("image_path"):
                            raw_path = str(part["image_path"]).strip()
                            image_url = (
                                raw_path
                                if raw_path.startswith(("http://", "https://"))
                                else f"{API_URL}{raw_path}"
                            )
                            st.image(
                                image_url,
                                width=250,
                                alt=f"{part['name']} ({part['part_number']})",
                            )

                        col1, col2, col3 = st.columns(3)

                        col1.metric("Part Number", part["part_number"])
                        col2.metric("Quantity", part["quantity"])
                        col3.metric("Price", format_price(part.get("price")))

                        st.write(
                            f"Category: {part.get('category') or 'Not specified'}"
                        )

                        st.write(
                            f"Description: {part.get('description') or 'Not available'}"
                        )

                        st.write(f"Supplier ID: {part['supplier_id']}")

                        st.divider()

                        confirm_key = f"confirm_delete_{part_id}"

                        if not st.session_state.get(confirm_key, False):

                            if st.button(
                                "🗑️ Delete Spare Part", key=f"delete_{part_id}"
                            ):
                                st.session_state[confirm_key] = True
                                st.rerun()

                        else:

                            st.warning(
                                f"Are you sure you want to delete {part['name']}?"
                            )

                            col_a, col_b = st.columns(2)

                            if col_a.button("Yes, Delete", key=f"confirm_{part_id}"):
                                try:
                                    delete_response = requests.delete(
                                        f"{API_URL}/parts/{part_id}",
                                        timeout=REQUEST_TIMEOUT,
                                    )

                                    if not delete_response.ok:
                                        st.error(
                                            "Unable to delete spare part: "
                                            f"{extract_api_error(delete_response)}"
                                        )
                                    else:
                                        st.session_state[confirm_key] = False
                                        st.success("Spare part deleted successfully!")
                                        st.rerun()

                                except requests.exceptions.Timeout:
                                    st.error(
                                        "The backend took too long to respond while "
                                        "deleting the spare part. Please try again."
                                    )
                                except requests.exceptions.RequestException as e:
                                    st.error(f"Unable to delete spare part: {e}")

                            if col_b.button("Cancel", key=f"cancel_{part_id}"):
                                st.session_state[confirm_key] = False
                                st.rerun()

            else:
                st.info("No spare parts available yet.")

    except requests.exceptions.Timeout:
        st.error(
            "The backend took too long to respond (it may be waking up). "
            "Please click Refresh Inventory in a few seconds."
        )
    except requests.exceptions.ConnectionError:
        st.error(
            "Cannot connect to the backend. Please ensure FastAPI is running."
        )
    except requests.exceptions.RequestException as e:
        st.error(f"Unable to retrieve inventory: {e}")
    except ValueError:
        st.error("Unexpected response received from the backend.")

# --------------------------------
# FOOTER
# --------------------------------

st.divider()

st.caption("Industrial SpareLink AI | Intelligent Industrial Procurement")
