#!/usr/bin/env python3
"""
Excel/CSV to YAML Converter for Business Glossary
Compatible with DataHub CLI
"""

import pandas as pd
import yaml
import os
import sys
import logging
from pathlib import Path
from datetime import datetime
import chardet
import hashlib
from typing import Dict, List, Tuple, Optional
import argparse

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('glossary_converter.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

class GlossaryConverter:
    """Convert Excel/CSV business glossary to DataHub-compatible YAML"""
    
    def __init__(self, input_file: str, output_dir: str, 
                 existing_terms_file: Optional[str] = None):
        self.input_file = input_file
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.existing_terms_file = existing_terms_file
        self.existing_terms = self._load_existing_terms()
        
    def _detect_encoding(self) -> str:
        """Detect file encoding"""
        with open(self.input_file, 'rb') as f:
            result = chardet.detect(f.read())
            return result['encoding'] or 'utf-8'
    
    def _load_existing_terms(self) -> set:
        """Load existing term names from YAML repository"""
        existing_terms = set()
        if self.existing_terms_file and Path(self.existing_terms_file).exists():
            with open(self.existing_terms_file, 'r', encoding='utf-8') as f:
                try:
                    data = yaml.safe_load(f)
                    if data and 'nodes' in data:
                        for node in data['nodes']:
                            if 'name' in node:
                                existing_terms.add(node['name'])
                except yaml.YAMLError as e:
                    logger.warning(f"Could not parse existing terms file: {e}")
        return existing_terms
    
    def validate_mandatory_fields(self, df: pd.DataFrame) -> Tuple[bool, List[str]]:
        """
        Validate mandatory fields: Subdomain, Term, Definition
        Returns (is_valid, error_messages)
        """
        errors = []
        
        # Check for column existence
        required_columns = ['Subdomain', 'Term', 'Definition']
        missing_columns = [col for col in required_columns if col not in df.columns]
        
        if missing_columns:
            errors.append(f"Missing required columns: {', '.join(missing_columns)}")
            return False, errors
        
        # Check for empty values
        for col in required_columns:
            empty_mask = df[col].isna() | (df[col].astype(str).str.strip() == '')
            if empty_mask.any():
                empty_rows = df.index[empty_mask].tolist()
                errors.append(f"Empty values in '{col}' at rows: {empty_rows}")
        
        return len(errors) == 0, errors
    
    def detect_duplicates(self, df: pd.DataFrame) -> Tuple[bool, List[str]]:
        """
        Detect duplicate terms within input file and against existing repository
        """
        warnings = []
        
        # Check duplicates within input file
        df['Term'] = df['Term'].astype(str).str.strip()
        duplicates = df[df.duplicated('Term', keep=False)]
        
        if not duplicates.empty:
            duplicate_terms = duplicates['Term'].unique()
            warnings.append(f"Duplicate terms found in input: {', '.join(duplicate_terms)}")
        
        # Check against existing terms
        if self.existing_terms:
            new_terms = set(df['Term'].unique())
            existing_overlap = new_terms.intersection(self.existing_terms)
            if existing_overlap:
                warnings.append(f"Terms already exist in repository: {', '.join(existing_overlap)}")
                return False, warnings
        
        return len(warnings) == 0, warnings
    
    def map_to_yaml_structure(self, df: pd.DataFrame) -> Dict:
        """
        Map DataFrame columns to YAML structure (Terms, Descriptions, Nodes)
        """
        glossary_data = {
            "version": "1.0",
            "generated_at": datetime.now().isoformat(),
            "source_file": self.input_file,
            "nodes": []
        }
        
        for _, row in df.iterrows():
            if pd.isna(row.get('Term', '')):
                continue
                
            # Generate unique ID for the term
            term_id = hashlib.md5(
                f"{row.get('Domain', '')}_{row.get('Subdomain', '')}_{row['Term']}".encode()
            ).hexdigest()[:12]
            
            # Create node structure
            node = {
                "id": f"urn:li:glossaryTerm:{term_id}",
                "type": "glossaryTerm",
                "name": str(row['Term']).strip(),
                "description": str(row.get('Definition', '')).strip(),
                "properties": {
                    "subdomain": str(row.get('Subdomain', '')).strip(),
                    "domain": str(row.get('Domain', '')).strip(),
                    "inherits_from": str(row.get('InheritFrom', '')).strip() if pd.notna(row.get('InheritFrom', '')) else None,
                    "contains": str(row.get('Contains', '')).strip() if pd.notna(row.get('Contains', '')) else None,
                    "confidentiality": str(row.get('Confidentiality', '')).strip() if pd.notna(row.get('Confidentiality', '')) else None,
                    "privacy": str(row.get('Privacy', '')).strip() if pd.notna(row.get('Privacy', '')) else None,
                    "related_assets": str(row.get('Related Assets [Schema.table.column]', '')).strip() 
                                    if pd.notna(row.get('Related Assets [Schema.table.column]', '')) else None,
                }
            }
            
            # Remove None values
            node['properties'] = {k: v for k, v in node['properties'].items() if v is not None}
            
            glossary_data['nodes'].append(node)
        
        return glossary_data
    
    def generate_yaml_output(self) -> Tuple[str, str]:
        """
        Generate YAML output file and recipe file
        """
        # Detect encoding and read file
        encoding = self._detect_encoding()
        logger.info(f"Detected encoding: {encoding}")
        
        # Read file based on extension
        file_ext = Path(self.input_file).suffix.lower()
        
        if file_ext == '.csv':
            df = pd.read_csv(self.input_file, encoding=encoding)
        elif file_ext in ['.xlsx', '.xls']:
            df = pd.read_excel(self.input_file)
        else:
            raise ValueError(f"Unsupported file format: {file_ext}")
        
        # Clean column names
        df.columns = df.columns.str.strip()
        
        # Validate mandatory fields
        is_valid, errors = self.validate_mandatory_fields(df)
        if not is_valid:
            for error in errors:
                logger.error(error)
            raise ValueError("Mandatory field validation failed")
        
        # Detect duplicates
        is_duplicate_free, duplicate_warnings = self.detect_duplicates(df)
        if not is_duplicate_free:
            for warning in duplicate_warnings:
                logger.error(warning)
            raise ValueError("Duplicate detection failed")
        
        # Map to YAML structure
        glossary_data = self.map_to_yaml_structure(df)
        
        # Generate output filename
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        base_name = Path(self.input_file).stem
        yaml_filename = f"{base_name}_glossary_{timestamp}.yaml"
        yaml_path = self.output_dir / yaml_filename
        
        # Write YAML file
        with open(yaml_path, 'w', encoding='utf-8') as f:
            yaml.dump(glossary_data, f, default_flow_style=False, allow_unicode=True, sort_keys=False)
        
        logger.info(f"YAML file generated: {yaml_path}")
        
        # Generate recipe file
        recipe = self.generate_recipe(base_name, yaml_filename)
        recipe_path = self.output_dir / f"{base_name}_recipe_{timestamp}.yaml"
        
        with open(recipe_path, 'w', encoding='utf-8') as f:
            yaml.dump(recipe, f, default_flow_style=False, allow_unicode=True, sort_keys=False)
        
        logger.info(f"Recipe file generated: {recipe_path}")
        
        return str(yaml_path), str(recipe_path)
    
    def generate_recipe(self, base_name: str, yaml_filename: str) -> Dict:
        """
        Generate DataHub recipe file for YAML ingestion
        """
        recipe = {
            "source": {
                "type": "file",
                "config": {
                    "filename": f"./output/{yaml_filename}"
                }
            },
            "sink": {
                "type": "datahub-rest",
                "config": {
                    "server": "http://localhost:8080",
                    "token": "${DATAHUB_TOKEN}"
                }
            },
            "transformers": [
                {
                    "type": "set-glossary-properties",
                    "config": {}
                }
            ]
        }
        
        return recipe

def main():
    """Main entry point for DataHub CLI integration"""
    parser = argparse.ArgumentParser(description='Convert Excel/CSV to YAML glossary')
    parser.add_argument('--input', '-i', required=True, help='Input Excel/CSV file path')
    parser.add_argument('--output', '-o', default='./output', help='Output directory for YAML files')
    parser.add_argument('--existing-terms', '-e', help='Path to existing terms YAML file for duplicate detection')
    parser.add_argument('--strict', '-s', action='store_true', help='Strict mode - fail on any warning')
    
    args = parser.parse_args()
    
    try:
        converter = GlossaryConverter(
            input_file=args.input,
            output_dir=args.output,
            existing_terms_file=args.existing_terms
        )
        
        yaml_file, recipe_file = converter.generate_yaml_output()
        print(f"SUCCESS: YAML file: {yaml_file}")
        print(f"SUCCESS: Recipe file: {recipe_file}")
        
    except Exception as e:
        logger.error(f"Conversion failed: {str(e)}")
        print(f"ERROR: {str(e)}")
        sys.exit(1)

if __name__ == "__main__":
    main()