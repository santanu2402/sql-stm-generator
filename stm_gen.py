import os
import json
import pandas as pd
from google import genai
from google.genai import types
from dotenv import load_dotenv

# 1. Setup & Configuration
load_dotenv()
API_KEY = os.getenv("GEMINI_API_KEY") 

if not API_KEY:
    raise ValueError("GEMINI_API_KEY not found. Please set it in your .env file.")

# Client Configuration for the new SDK
client = genai.Client(api_key=API_KEY)

# Using the requested model
MODEL_NAME = "gemini-3-flash-preview"

def get_stm_mappings(sql_content):

    # System prompt
    system_instruction = """
    You are an expert Data Engineer and Data Architect specialized in reverse-engineering SQL code.
    
    Your Task: Analyze the provided SQL Stored Procedure and extract the Source-to-Target Mappings.
    
    Output Format: Return a strict JSON array containing objects. Do not include markdown formatting (like ```json) or conversational text. Just the raw JSON.
    
    Keys Definition:
    - source_table: Name of the source table(s).
    - source_column: Name of the source column(s).
    - check_logic: Filtering conditions/WHERE clauses.
    - target_table: Name of the target table or "OUTPUT".
    - target_column: Name of the target column.
    - transformation_logic: The precise SQL logic (formulas, CASE statements).
    - business_rule: Concise explanation.

    Note:
    - In the transformation_logic field, always expand variables to their full SQL expression (formulas/CASE statements). Do not use natural language descriptions like 'calculated value'.
    """

    # Example Input (One shot)
    example_input_sql = """
    CREATE OR REPLACE PROCEDURE update_invoice_status(p_month INT, p_year INT)
    RETURNS TABLE (processed_count INT, total_amount DECIMAL(12,2))
    AS $$
    DECLARE
        r_invoice RECORD;
        v_processed_count INT := 0;
        v_total_amount DECIMAL(12,2) := 0;
        v_new_status VARCHAR(20);
    BEGIN
        FOR r_invoice IN 
            SELECT i.id, i.amount, i.due_date, c.credit_rating, p.payment_amount
            FROM invoices i
            JOIN customers c ON i.customer_id = c.id
            LEFT JOIN payments p ON i.id = p.invoice_id
            WHERE EXTRACT(MONTH FROM i.invoice_date) = p_month
              AND i.status = 'PENDING'
        LOOP
            BEGIN
                v_new_status := CASE
                    WHEN r_invoice.payment_amount >= r_invoice.amount THEN 'PAID'
                    WHEN CURRENT_DATE > r_invoice.due_date THEN 'OVERDUE'
                    ELSE 'PENDING'
                END;
                
                UPDATE invoices SET status = v_new_status, last_updated = NOW() WHERE id = r_invoice.id;
                
                v_processed_count := v_processed_count + 1;
                v_total_amount := v_total_amount + r_invoice.amount;
            EXCEPTION WHEN OTHERS THEN
                INSERT INTO error_log (invoice_id, error_msg) VALUES (r_invoice.id, SQLERRM);
            END;
        END LOOP;
        RETURN QUERY SELECT v_processed_count, v_total_amount;
    END;
    $$;
    """
    # Example Output (One shot)
    example_output_json = json.dumps([
        {
            "source_table": "invoices, payments",
            "source_column": "payment_amount, amount, due_date",
            "target_table": "invoices",
            "target_column": "status",
            "transformation_logic": "CASE WHEN payment_amount >= amount THEN 'PAID' WHEN CURRENT_DATE > due_date THEN 'OVERDUE' ELSE 'PENDING' END",
            "check_logic": "i.status = 'PENDING' AND EXTRACT(MONTH FROM i.invoice_date) = p_month",
            "business_rule": "Update status based on payment completeness and due date."
        },
        {
            "source_table": "System",
            "source_column": "NOW()",
            "target_table": "invoices",
            "target_column": "last_updated",
            "transformation_logic": "NOW()",
            "check_logic": "i.status = 'PENDING' AND EXTRACT(MONTH FROM i.invoice_date) = p_month",
            "business_rule": "Timestamp of processing."
        },
        {
            "source_table": "invoices",
            "source_column": "id",
            "target_table": "error_log",
            "target_column": "invoice_id",
            "transformation_logic": "Direct Mapping",
            "check_logic": "EXCEPTION WHEN OTHERS",
            "business_rule": "Log the ID of the failed invoice."
        },
        {
            "source_table": "System",
            "source_column": "SQLERRM",
            "target_table": "error_log",
            "target_column": "error_msg",
            "transformation_logic": "Capture System Error",
            "check_logic": "EXCEPTION WHEN OTHERS",
            "business_rule": "Log the system error message."
        },
        {
            "source_table": "invoices",
            "source_column": "N/A",
            "target_table": "OUTPUT",
            "target_column": "processed_count",
            "transformation_logic": "COUNT(*)",
            "check_logic": "Loop Iteration",
            "business_rule": "Return count of processed records."
        },
        {
            "source_table": "invoices",
            "source_column": "amount",
            "target_table": "OUTPUT",
            "target_column": "total_amount",
            "transformation_logic": "SUM(amount)",
            "check_logic": "Loop Iteration",
            "business_rule": "Return total amount of processed records."
        }
    ])

    # Constructing the Final Prompt
    full_prompt = f"""
    Example Input:
    {example_input_sql}

    Example Output:
    {example_output_json}

    Actual Task:
    Extract the mappings for the following SQL Procedure:
    {sql_content}
    """

    try:
        response = client.models.generate_content(
            model=MODEL_NAME,
            contents=full_prompt,
            config=types.GenerateContentConfig(
                temperature=0.1, # Low temperature for precision
                response_mime_type="application/json",
                system_instruction=system_instruction
            )
        )
        return response.text
    except Exception as e:
        return json.dumps({"error": str(e)})

# Parses the JSON response and saves to both Excel and JSON formats
def save_mappings_to_files(result_text, output_excel="stm_mapping.xlsx", output_json="stm_output.json"):
    try:
        # Clean Markdown (if present)
        clean_text = str(result_text)
        if "```json" in clean_text:
            clean_text = clean_text.split("```json")[1].split("```")[0]
        elif "```" in clean_text:
            clean_text = clean_text.split("```")[1].split("```")[0]
        
        clean_text = clean_text.strip()
        
        # Parse JSON
        data = json.loads(clean_text)
        
        # Normalize structure (Handle list vs dict wrapper)
        mappings = []
        if isinstance(data, list):
            mappings = data
        elif isinstance(data, dict):
            # Sometimes models wrap output in a root key
            mappings = data.get("mappings", data.get("result", []))
        
        # Save to both formats
        if mappings:
            # Save to JSON (for debugging)
            with open(output_json, 'w') as f:
                json.dump(mappings, f, indent=4)
            print(f"Successfully saved JSON to {output_json}")
            
            # Save to Excel
            df = pd.DataFrame(mappings)
            # If Ordering is Needed
            preferred_order = [
                "source_table", "source_column", 
                "target_table", "target_column", 
                "transformation_logic", "check_logic", "business_rule"
            ]
            
            # Select columns that exist in the dataframe
            cols_to_use = [col for col in preferred_order if col in df.columns]
            # Add any extra columns that might be present
            cols_to_use += [col for col in df.columns if col not in preferred_order]
            
            df = df[cols_to_use]
            
            df.to_excel(output_excel, index=False)
            print(f"Successfully saved Excel to {output_excel}")
        else:
            print("No mappings found in response.")
            print("Raw Data:", data)

    except json.JSONDecodeError:
        print("Error: Result is not valid JSON.")
        print("Raw result:", result_text)
    except Exception as e:
        print(f"Error processing result: {e}")

# 6. Main Execution
if __name__ == "__main__":
    input_file = "input_sp.sql"
    output_excel = "stm_output.xlsx"
    output_json = "stm_output.json"
    
    # Create a dummy file if it doesn't exist for first run
    if not os.path.exists(input_file):
        with open(input_file, "w") as f:
            f.write("-- PASTE YOUR SQL STORED PROCEDURE HERE")
        print(f"Created {input_file}. Please paste your SQL there and run again.")
    else:
        print(f"Reading SQL from {input_file}...")
        with open(input_file, "r") as f:
            sql_content = f.read()

        if len(sql_content) < 50:
            print("SQL file looks empty. Please paste your stored procedure.")
        else:
            print(f"Analyzing SQL with {MODEL_NAME}...")
            json_result = get_stm_mappings(sql_content)
            
            print("Saving to Excel and JSON...")
            save_mappings_to_files(json_result, output_excel, output_json)