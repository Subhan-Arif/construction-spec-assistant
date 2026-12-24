import streamlit as st
import requests
import os


st.set_page_config(
    page_title="Construction Specification Assistant",
    page_icon="🏗️",
    layout="wide"
)

st.title("🏗️ Construction Specification Assistant")

st.write(
    "Ask questions about construction specifications "
    "and get AI-powered answers grounded in your documents."
)

API_BASE_URL = os.getenv(
    "API_BASE_URL",
    "http://127.0.0.1:8000"
)


def get_documents(project_key):
    url = f"{API_BASE_URL}/projects/{project_key}/documents"

    response = requests.get(url, timeout=30)

    response.raise_for_status()

    return response.json()

        
def preview_document(uploaded_file):
    url = f"{API_BASE_URL}/documents/preview"

    files = {
        "file": (
            uploaded_file.name,
            uploaded_file.getvalue(),
            uploaded_file.type
        )
    }

    response = requests.post(
        url,
        files=files,
        timeout=60
    )

    response.raise_for_status()

    return response.json()

def index_revision(project_key, document_code, revision_no):
    url = (
        f"{API_BASE_URL}/projects/{project_key}"
        f"/documents/{document_code}"
        f"/revisions/{revision_no}/index"
    )

    response = requests.post(
        url,
        timeout=120
    )

    response.raise_for_status()

    return response.json()


def ask_question(project_key, document_code, question):
    url = (
        f"{API_BASE_URL}/projects/{project_key}"
        f"/documents/{document_code}/answer"
    )

    response = requests.post(
        url,
        json={"question": question},
        timeout=120
    )

    response.raise_for_status()

    return response.json()



st.divider()

st.subheader("Document Management")

project_key = st.text_input(
    "Project Key",
    value="office-renovation"
)

if st.button("Load Documents"):

    if not project_key.strip():
        st.warning("Please enter a project key.")

    else:
        try:                      
       
            with st.spinner("Loading documents..."):
                data = get_documents(project_key)

            st.success("Documents loaded successfully!")

            st.write("Project:", data["project_key"])

            if data["revisions"]:
                st.dataframe(
                    data["revisions"],
                    use_container_width=True
                )
            else:
                st.info("No documents found for this project.")


            
        except requests.exceptions.HTTPError as error:
            try:
                detail = error.response.json().get("detail", str(error))
            except ValueError:
                detail = str(error)

            st.error(f"Document loading failed: {detail}")

        except requests.exceptions.ConnectionError:
            st.error("Could not connect to FastAPI. Make sure the backend is running.")

        except requests.exceptions.Timeout:
            st.error("The request timed out. Please try again.")

        except requests.exceptions.RequestException as error:
            st.error(f"An unexpected API error occurred: {error}")




st.divider()

st.subheader("PDF Document Preview")

uploaded_file = st.file_uploader(
    "Upload a specification PDF",
    type=["pdf"]
)

if uploaded_file is not None:

    st.write("Selected file:", uploaded_file.name)

    if st.button("Preview PDF"):

        try:
            
            with st.spinner("Extracting PDF pages..."):
                preview = preview_document(uploaded_file)

            st.success("PDF preview generated successfully!")

            st.write("Filename:", preview["filename"])
            st.write("Total pages:", preview["page_count"])

            for page in preview["pages"]:
                with st.expander(f"Page {page['page_number']}"):
                    st.text(page["text"])


            
        except requests.exceptions.HTTPError as error:
            try:
                detail = error.response.json().get("detail", str(error))
            except ValueError:
                detail = str(error)

            st.error(f"PDF preview failed: {detail}")

        except requests.exceptions.ConnectionError:
            st.error("Could not connect to FastAPI. Make sure the backend is running.")

        except requests.exceptions.Timeout:
            st.error("The request timed out. Please try again.")

        except requests.exceptions.RequestException as error:
            st.error(f"An unexpected API error occurred: {error}")
            

st.divider()

st.subheader("Index Document Revision")

index_project_key = st.text_input(
    "Project Key for Indexing",
    value="office-renovation",
    key="index_project_key"
)

if st.button("Load Revisions"):

    if not index_project_key.strip():
        st.warning("Please enter a project key.")

    else:
        try:
            with st.spinner("Loading revisions..."):
                data = get_documents(index_project_key)


            with st.spinner("Loading revisions..."):
                data = get_documents(index_project_key)

            st.session_state["index_revisions"] = data["revisions"]

            st.success("Revisions loaded successfully!")


        except requests.exceptions.HTTPError as error:
            try:
                detail = error.response.json().get("detail", str(error))
            except ValueError:
                detail = str(error)

            st.error(f"Revision loading failed: {detail}")

        except requests.exceptions.ConnectionError:
            st.error("Could not connect to FastAPI. Make sure the backend is running.")

        except requests.exceptions.Timeout:
            st.error("The request timed out. Please try again.")

        except requests.exceptions.RequestException as error:
            st.error(f"An unexpected API error occurred: {error}")
        
if "index_revisions" in st.session_state:

    revisions = st.session_state["index_revisions"]

    if revisions:

        document_codes = sorted(
            set(revision["document_code"] for revision in revisions)
        )

        selected_document = st.selectbox(
            "Select Document",
            document_codes
        )

        document_revisions = [
            revision
            for revision in revisions
            if revision["document_code"] == selected_document
        ]

        revision_numbers = sorted(
            [revision["revision_no"] for revision in document_revisions]
        )

        selected_revision = st.selectbox(
            "Select Revision",
            revision_numbers
        )
        
    if st.button("Index Revision"):

        if not index_project_key.strip():
            st.warning("Please enter a project key.")

        else:
            try:
                
                with st.spinner("Indexing document revision..."):
                    result = index_revision(
                        index_project_key,
                        selected_document,
                        selected_revision
                    )

                st.success("Revision indexed successfully!")

                st.write("Project:", result["project_key"])
                st.write("Document:", result["document_code"])
                st.write("Revision:", result["revision_no"])
                st.write("Pages saved:", result["pages_saved"])


            except requests.exceptions.HTTPError as error:

                try:
                    detail = error.response.json().get("detail", str(error))
                except ValueError:
                    detail = str(error)

                st.error(f"Revision indexing failed: {detail}")

            except requests.exceptions.ConnectionError:
                st.error("Could not connect to FastAPI. Make sure the backend is running.")

            except requests.exceptions.Timeout:
                st.error("The request timed out. Please try again.")

            except requests.exceptions.RequestException as error:
                st.error(f"An unexpected API error occurred: {error}")

    else:
        st.info("No revisions available for indexing.")


st.divider()

st.subheader("Ask a Question")

question_project_key = st.text_input(
    "Project Key",
    value="office-renovation",
    key="question_project_key"
)

question_document_code = st.text_input(
    "Document Code",
    value="FIN-001",
    key="question_document_code"
)

question = st.text_area(
    "Enter your question",
    placeholder="Example: How many coats of paint are required?",
    height=100
)

if st.button("Ask Question"):

    if not question_project_key.strip():
        st.warning("Please enter a project key.")

    elif not question_document_code.strip():
        st.warning("Please enter a document code.")

    elif not question.strip():
        st.warning("Please enter a question.")

    else:
        try:            

            with st.spinner("Searching documents and generating an answer..."):

                result = ask_question(
                    question_project_key,
                    question_document_code,
                    question
                )

            st.success("Answer generated successfully!")

            

            st.markdown("### Answer")
            st.write(result["answer"])

            st.divider()

            st.markdown("### Model Information")

            st.write("Retrieval Model:", result["retrieval_model"])
            st.write("Generation Model:", result["generation_model"])

            st.markdown("### Sources")



            if result["sources"]:

                st.dataframe(
                    result["sources"],
                    use_container_width=True,
                    hide_index=True
                )

            else:
                st.info("No relevant source pages were found.")



        except requests.exceptions.HTTPError as error:
            try:
                detail = error.response.json().get("detail", str(error))
            except ValueError:
                detail = str(error)

            st.error(f"Answer generation failed: {detail}")

        except requests.exceptions.ConnectionError:
            st.error("Could not connect to FastAPI. Make sure the backend is running.")

        except requests.exceptions.Timeout:
            st.error("The request timed out. Please try again.")

        except requests.exceptions.RequestException as error:
            st.error(f"An unexpected API error occurred: {error}")
