"""Setup configuration for jsonq."""
from setuptools import setup

with open("README.md", "r", encoding="utf-8") as fh:
    long_description = fh.read()

setup(
    name="jsonq",
    version="1.0.0",
    author="Jerrytriple8",
    description="A lightweight CLI tool for querying, filtering, and transforming JSON data",
    long_description=long_description,
    long_description_content_type="text/markdown",
    url="https://github.com/Jerrytriple8/jsonq",
    py_modules=["jsonq"],
    python_requires=">=3.7",
    entry_points={
        "console_scripts": [
            "jsonq=jsonq:main",
        ],
    },
    classifiers=[
        "Development Status :: 4 - Beta",
        "Environment :: Console",
        "Intended Audience :: Developers",
        "License :: OSI Approved :: MIT License",
        "Operating System :: OS Independent",
        "Programming Language :: Python :: 3",
        "Programming Language :: Python :: 3.7",
        "Programming Language :: Python :: 3.8",
        "Programming Language :: Python :: 3.9",
        "Programming Language :: Python :: 3.10",
        "Programming Language :: Python :: 3.11",
        "Programming Language :: Python :: 3.12",
        "Topic :: Software Development :: Libraries",
        "Topic :: Utilities",
    ],
)
