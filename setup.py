from setuptools import find_packages, setup


setup(
    name="veltra-sandbox",
    version="0.2.0",
    description="Veltra sandbox financial infrastructure prototype",
    packages=find_packages(include=("veltra", "veltra.*", "backend", "backend.*")),
    python_requires=">=3.11",
    entry_points={"console_scripts": ["veltra=veltra.cli:main"]},
    include_package_data=True,
    package_data={"backend": ["ui/*.html", "ui/*.css", "ui/*.js", "ui/brand/*.svg", "ui/brand/manifest.json"]},
)
