# SQL to STM Mapping Generator

Automatically reverse-engineers SQL stored procedures into **Source-to-Target Mappings** (STM) using **Gemini 3 Flash Preview** with one-shot prompting.

## Features

- 🤖 **AI-Powered Analysis**: Uses Gemini 3 Flash to intelligently extract mappings
- 📊 **Dual Output**: Generates both Excel (.xlsx) and JSON formats
- 🎯 **One-Shot Learning**: Includes example-based prompting for accurate results
- 🔍 **Comprehensive Mapping**: Captures source/target tables, columns, transformations, business rules
- ⚡ **Production Ready**: Handles complex SQL including CASE statements, JOINs, exceptions

## Quick Start

### 1. Installation

```bash
pip install -r requirements.txt
```

### 2. Configuration

Create a `.env` file with your Gemini API key:

```bash
GEMINI_API_KEY=your_api_key_here
```

### 3. Usage

1. Paste your SQL stored procedure into `input_sp.sql`
2. Run the script:

```bash
python stm_gen.py
```

3. Results are saved to:
   - `stm_output.xlsx` - Excel format for business users
   - `stm_output.json` - JSON format for debugging/integration

## Output Format

Each mapping includes:

- **source_table**: Name of source table(s)
- **source_column**: Source column(s) used
- **target_table**: Target table or "OUTPUT"
- **target_column**: Target column being populated
- **transformation_logic**: Full SQL expression/formula
- **check_logic**: WHERE clauses and conditions
- **business_rule**: Natural language explanation

## Example

**Input**: Employee salary update procedure with performance-based increments

**Output**: 8 detailed mappings covering:
- Salary calculations with CASE statements
- Audit logging
- Error handling
- Return parameters

## Requirements

- Python 3.8+
- google-genai
- pandas
- openpyxl
- python-dotenv

## License

MIT
