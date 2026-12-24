import json
import os
from dotenv import load_dotenv
from langchain_core.prompts import ChatPromptTemplate
from langchain_google_genai import ChatGoogleGenerativeAI
from pydantic import BaseModel, Field

from anomaly_checker import check_order_anomalies

load_dotenv()


class ExtractedOrder(BaseModel):
    product_id: int | None = Field(
        default=None, description="Numeric product ID / SKU mentioned in the order"
    )
    requested_qty: int | None = Field(
        default=None, description="Requested quantity of units to order"
    )
    quoted_price: float | None = Field(
        default=None, description="Quoted unit price if mentioned by the buyer"
    )
    customer_id: int | None = Field(
        default=None, description="Numeric customer ID if mentioned"
    )


def build_llm() -> ChatGoogleGenerativeAI:
    if not os.getenv("GOOGLE_API_KEY"):
        raise ValueError("GOOGLE_API_KEY not found in environment/.env.")
    return ChatGoogleGenerativeAI(model="gemini-3.5-flash", temperature=0)


def extract_order_details(order_text: str, llm: ChatGoogleGenerativeAI) -> ExtractedOrder:
    extractor = llm.with_structured_output(ExtractedOrder)
    prompt = ChatPromptTemplate.from_messages(
        [
            (
                "system",
                "You extract wholesale order fields from messy customer messages. "
                "Only extract values explicitly present; set missing fields to null.",
            ),
            ("human", "{order_text}"),
        ]
    )
    chain = prompt | extractor
    return chain.invoke({"order_text": order_text})


def run_order_agent(order_text: str, db_path: str = "wholesale.db") -> dict:
    llm = build_llm()
    extracted = extract_order_details(order_text, llm)

    if extracted.product_id is None or extracted.requested_qty is None:
        return {
            "extracted": extracted.model_dump(),
            "check_result": {
                "status": "FLAGGED",
                "anomalies": [
                    "Missing required order details: could not reliably detect product_id or requested_qty."
                ],
                "recommended_action": "Ask buyer for clear Product ID and quantity before processing.",
            },
            "response_draft": (
                "Hi, thanks for reaching out! Could you please confirm the exact Product ID "
                "and quantity you need so we can check stock and pricing for you?"
            ),
        }

    check_result = check_order_anomalies(
        product_id=extracted.product_id,
        requested_qty=extracted.requested_qty,
        quoted_price=extracted.quoted_price,
        customer_id=extracted.customer_id,
        db_path=db_path,
    )

    summary_prompt = ChatPromptTemplate.from_messages(
        [
            (
                "system",
                "You are a wholesale operations assistant. Given the extracted order and "
                "deterministic anomaly check result, write a concise response with two sections:\n"
                "1) Ops Summary (status, key numbers, anomalies if any)\n"
                "2) Customer Reply Draft (polite, clear, actionable)\n"
                "Do not invent stock or price numbers beyond the provided JSON.",
            ),
            (
                "human",
                "Original message:\n{order_text}\n\n"
                "Extracted fields:\n{extracted_json}\n\n"
                "Anomaly check result:\n{check_json}",
            ),
        ]
    )

    response_msg = (summary_prompt | llm).invoke(
        {
            "order_text": order_text,
            "extracted_json": json.dumps(extracted.model_dump(), indent=2),
            "check_json": json.dumps(check_result, indent=2),
        }
    )

    return {
        "extracted": extracted.model_dump(),
        "check_result": check_result,
        "agent_response": response_msg.content,
    }


if __name__ == "__main__":
    sample_msg = input("\nPaste messy customer order message: ").strip()
    if sample_msg:
        output = run_order_agent(sample_msg)
        print("\n--- Extracted Fields ---")
        print(output["extracted"])
        print("\n--- Anomaly Check ---")
        print(output["check_result"])
        print("\n--- Agent Output ---")
        print(output.get("agent_response") or output.get("response_draft")) 