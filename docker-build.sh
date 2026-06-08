#!/bin/sh

set -e

IMAGE_NAME="ghcr.io/jchavesm64/faro-einvoice"

VERSION=$(python -c "
import tomllib
with open('pyproject.toml', 'rb') as f:
    data = tomllib.load(f)
print(data['project']['version'])
")

show_help() {
    echo ""
    echo "Usage:"
    echo "  ./docker.sh build      Build Docker images"
    echo "  ./docker.sh push       Push Docker images to GHCR"
    echo "  ./docker.sh release    Build + Push"
    echo "  ./docker.sh version    Show current version"
    echo ""
}

build_image() {
    echo "[+] Building version: $VERSION"

    docker build \
        --build-arg VERSION=$VERSION \
        -t $IMAGE_NAME:v$VERSION \
        -t $IMAGE_NAME:latest \
        .

    echo ""
    echo "[+] Build completed successfully"
    echo "[+] Images created:"
    echo "    - $IMAGE_NAME:v$VERSION"
    echo "    - $IMAGE_NAME:latest"
}

push_image() {
    echo "[+] Pushing images to GHCR..."

    docker push $IMAGE_NAME:v$VERSION
    docker push $IMAGE_NAME:latest

    echo ""
    echo "[+] Push completed successfully"
}

show_version() {
    echo "Current version: $VERSION"
}

case "$1" in
    build)
        build_image
        ;;

    push)
        push_image
        ;;

    release)
        build_image
        push_image
        ;;

    version)
        show_version
        ;;

    *)
        show_help
        exit 1
        ;;
esac