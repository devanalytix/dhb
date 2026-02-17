# Business Glossary Converter for DataHub

Convert Excel/CSV business glossary files to DataHub-compatible YAML format with automatic validation and duplicate detection.

## Features

- ✅ Supports CSV and Excel files with any encoding
- ✅ Mandatory field validation (Subdomain, Term, Definition)
- ✅ Duplicate detection within input and against existing repository
- ✅ Automatic YAML generation with DataHub-compatible format
- ✅ Recipe file generation for DataHub ingestion
- ✅ VSCode integration with debugging configurations
- ✅ Full error logging and reporting

## Quick Start

### Installation

```bash
# Clone repository
git clone <your-repo-url>
cd business-glossary-converter

# Create virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Install package in development mode
pip install -e .