# Maintainer: Wynn014
# Local Arch package for Prism. From a clone of this repo:
#   makepkg -si
pkgname=prism-cli
pkgver=1.1.0
pkgrel=1
pkgdesc="Ask one question, watch multiple AI models answer in parallel, then synthesize a judged final answer"
arch=('any')
url="https://github.com/Wynn014/prism"
license=('custom')
depends=('python' 'python-openai' 'python-rich')
optdepends=(
    'wl-clipboard: copy the final answer with prism --copy on Wayland'
    'libnotify: desktop notifications with prism --notify'
)
makedepends=('python-build' 'python-installer' 'python-wheel' 'python-setuptools')
source=()
sha256sums=()

build() {
    cd "$startdir"
    python -m build --wheel --no-isolation
}

package() {
    cd "$startdir"
    python -m installer --destdir="$pkgdir" dist/*.whl
    install -Dm644 README.md "$pkgdir/usr/share/doc/$pkgname/README.md"
}
