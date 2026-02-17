from setuptools import setup, find_packages

setup(
    name="business-glossary-converter",
    version="1.0.0",
    packages=find_packages(),
    install_requires=[
        'pandas>=2.0.0',
        'openpyxl>=3.1.0',
        'pyyaml>=6.0',
        'chardet>=5.1.0',
    ],
    entry_points={
        'console_scripts': [
            'glossary-convert=scripts.excel_to_yaml_converter:main',
            'glossary-ingest=datahub_cli_integration:main',
        ],
    },
    author="Your Organization",
    description="Business Glossary Excel to YAML Converter for DataHub",
    python_requires='>=3.8',
)