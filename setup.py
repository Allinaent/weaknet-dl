from setuptools import setup, find_packages

setup(
    name="weaknet-dl",
    version="0.1.0",
    description="A robust download tool for weak network environments using Tenacity",
    author="WeakNet DL",
    packages=find_packages(),
    install_requires=[
        "tenacity>=8.2.0",
        "requests>=2.31.0",
        "tqdm>=4.65.0",
    ],
    entry_points={
        "console_scripts": [
            "weaknet-dl=weaknet_dl.cli:main",
        ],
    },
    python_requires=">=3.8",
)
