from __future__ import annotations
import argparse
import os
import sqlite3
import sys
import tempfile
from dataclasses import dataclass
from typing import Optional, List

DB_NAME = os.getenv("ESTOQUE_DB", "estoque.db")

@dataclass
class Produto:
    id: Optional[int]
    nome: str
    quantidade: int
    preco: float

def is_interactive() -> bool:
    try:
        return sys.stdin.isatty()
    except Exception:
        return False

def safe_input(prompt: str) -> Optional[str]:
    try:
        return input(prompt)
    except (OSError, EOFError):
        return None

def get_connection() -> sqlite3.Connection:
    use_uri = str(DB_NAME).startswith("file:")
    conn = sqlite3.connect(DB_NAME, uri=use_uri)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn

def init_db() -> None:
    with get_connection() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS produtos (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                nome TEXT NOT NULL UNIQUE,
                quantidade INTEGER NOT NULL CHECK (quantidade >= 0),
                preco REAL NOT NULL CHECK (preco >= 0)
            );
        """)
        conn.execute("CREATE INDEX IF NOT EXISTS idx_produtos_nome ON produtos(nome);")

def criar_produto(nome: str, quantidade: int, preco: float) -> int:
    with get_connection() as conn:
        cur = conn.execute(
            "INSERT INTO produtos (nome, quantidade, preco) VALUES (?, ?, ?)",
            (nome.strip(), quantidade, preco),
        )
        return cur.lastrowid

def listar_produtos() -> List[Produto]:
    with get_connection() as conn:
        cur = conn.execute("SELECT id, nome, quantidade, preco FROM produtos ORDER BY id;")
        return [
            Produto(id=row["id"], nome=row["nome"], quantidade=row["quantidade"], preco=row["preco"])
            for row in cur.fetchall()
        ]

def obter_produto_por_id(produto_id: int) -> Optional[Produto]:
    with get_connection() as conn:
        cur = conn.execute("SELECT id, nome, quantidade, preco FROM produtos WHERE id = ?;", (produto_id,))
        row = cur.fetchone()
        return Produto(id=row["id"], nome=row["nome"], quantidade=row["quantidade"], preco=row["preco"]) if row else None

def atualizar_produto(produto_id: int, nova_quantidade: int, novo_preco: float) -> bool:
    with get_connection() as conn:
        cur = conn.execute("UPDATE produtos SET quantidade = ?, preco = ? WHERE id = ?;",
                          (nova_quantidade, novo_preco, produto_id))
        return cur.rowcount > 0

def deletar_produto(produto_id: int) -> bool:
    with get_connection() as conn:
        cur = conn.execute("DELETE FROM produtos WHERE id = ?;", (produto_id,))
        return cur.rowcount > 0

def limpar_tela() -> None:
    if is_interactive():
        os.system("cls" if os.name == "nt" else "clear")

def pausar() -> None:
    if is_interactive():
        safe_input("\nPressione ENTER para continuar...")

def print_titulo(txt: str) -> None:
    print("=" * 60)
    print(txt.center(60))
    print("=" * 60)

def print_produtos(todos: List[Produto]) -> None:
    if not todos:
        print("\nNenhum produto cadastrado.")
        return
    print(f"\n{'ID':<5} {'NOME':<30} {'QTD':>10} {'PREÇO (R$)':>12}")
    print("-" * 60)
    for p in todos:
        print(f"{p.id or 0:<5} {p.nome[:30]:<30} {p.quantidade:>10d} {p.preco:>12.2f}")

def ler_int(mensagem: str, minimo: Optional[int] = None) -> int:
    while True:
        valor = safe_input(mensagem)
        if valor is None:
            raise RuntimeError("Entrada interativa indisponível. Use subcomandos CLI.")
        try:
            n = int(valor.strip())
            if minimo is not None and n < minimo:
                print(f"Valor deve ser >= {minimo}.")
                continue
            return n
        except ValueError:
            print("Entrada inválida. Digite um número inteiro.")

def ler_float(mensagem: str, minimo: Optional[float] = None) -> float:
    while True:
        valor = safe_input(mensagem)
        if valor is None:
            raise RuntimeError("Entrada interativa indisponível. Use subcomandos CLI.")
        try:
            n = float(valor.strip().replace(",", "."))
            if minimo is not None and n < minimo:
                print(f"Valor deve ser >= {minimo}.")
                continue
            return n
        except ValueError:
            print("Entrada inválida. Digite um número.")


def opcao_criar() -> None:
    print_titulo("Cadastrar novo produto")
    nome = safe_input("Nome do produto: ")
    if not nome or not nome.strip():
        print("Nome não pode ser vazio.")
        return
    quantidade = ler_int("Quantidade (>= 0): ", minimo=0)
    preco = ler_float("Preço (>= 0): R$ ", minimo=0.0)
    try:
        novo_id = criar_produto(nome, quantidade, preco)
        print(f"\n✅ Produto criado com sucesso! ID = {novo_id}")
    except sqlite3.IntegrityError as e:
        msg = "\n❌ Erro: já existe um produto com esse nome." if "UNIQUE" in str(e).upper() else f"\n❌ Erro de integridade: {e}"
        print(msg)


def opcao_listar() -> None:
    print_titulo("Lista de produtos")
    todos = listar_produtos()
    print_produtos(todos)


def opcao_atualizar() -> None:
    print_titulo("Atualizar produto (QTD e Preço)")
    produto_id = ler_int("ID do produto a atualizar: ", minimo=1)
    existente = obter_produto_por_id(produto_id)
    if not existente:
        print("\n❌ ID não encontrado.")
        return
    print("\nProduto atual:")
    print_produtos([existente])
    nova_qtd = ler_int("Nova quantidade (>= 0): ", minimo=0)
    novo_preco = ler_float("Novo preço (>= 0): R$ ", minimo=0.0)
    ok = atualizar_produto(produto_id, nova_qtd, novo_preco)
    if ok:
        print("\n✅ Atualizado com sucesso!")
    else:
        print("\n❌ Nada foi atualizado (ID inexistente?).")


def opcao_deletar() -> None:
    print_titulo("Deletar produto")
    produto_id = ler_int("ID do produto a deletar: ", minimo=1)
    existente = obter_produto_por_id(produto_id)
    if not existente:
        print("\n❌ ID não encontrado.")
        return
    print("\nVocê vai deletar:")
    print_produtos([existente])
    conf = safe_input("Tem certeza? (s/N): ")
    if (conf or "n").strip().lower() == "s":
        print("\n🗑️  Produto deletado." if deletar_produto(produto_id) else "\n❌ Falha ao deletar.")
    else:
        print("\nOperação cancelada.")

def menu() -> str:
    print_titulo("Sistema de Estoque - CRUD (SQLite)")
    print("[1] Cadastrar produto\n[2] Listar produtos\n[3] Atualizar produto (QTD e Preço)\n[4] Deletar produto\n[0] Sair")
    escolha = safe_input("\nEscolha uma opção: ")
    if escolha is None:
        raise RuntimeError("Entrada interativa indisponível. Utilize o modo CLI.")
    return escolha.strip()

def cli_add(args: argparse.Namespace) -> None:
    init_db()
    try:
        novo_id = criar_produto(args.nome, args.quantidade, args.preco)
        print(f"Criado ID={novo_id} | nome={args.nome} | qtd={args.quantidade} | preco={args.preco:.2f}")
    except sqlite3.IntegrityError as e:
        print(f"Erro: {e}")
        sys.exit(1)

def cli_list(_: argparse.Namespace) -> None:
    init_db()
    print_produtos(listar_produtos())

def cli_update(args: argparse.Namespace) -> None:
    init_db()
    if atualizar_produto(args.id, args.quantidade, args.preco):
        print(f"Atualizado ID={args.id} -> qtd={args.quantidade}, preco={args.preco:.2f}")
    else:
        print("ID não encontrado.")
        sys.exit(2)

def cli_delete(args: argparse.Namespace) -> None:
    init_db()
    if deletar_produto(args.id):
        print(f"Deletado ID={args.id}")
    else:
        print("ID não encontrado.")
        sys.exit(2)

def with_temp_db(test_func) -> None:
    global DB_NAME
    old = DB_NAME
    fd, tmp_path = tempfile.mkstemp(prefix="estoque_test_", suffix=".db")
    os.close(fd)
    try:
        DB_NAME = tmp_path
        init_db()
        test_func()
        print("[OK] Teste finalizado com sucesso.")
    finally:
        try:
            os.remove(tmp_path)
        except OSError:
            pass
        DB_NAME = old


def run_tests() -> None:
    def _tests():
        itens = listar_produtos()
        assert len(itens) == 0, "Banco deveria iniciar vazio"
        
        id1 = criar_produto("Arroz", 10, 5.5)
        id2 = criar_produto("Feijão", 8, 8.25)
        assert isinstance(id1, int) and isinstance(id2, int)
        
        itens = listar_produtos()
        assert len(itens) == 2 and {p.nome for p in itens} == {"Arroz", "Feijão"}
        
        try:
            criar_produto("Arroz", 1, 1.0)
            raise AssertionError("Inserção duplicada deveria falhar")
        except sqlite3.IntegrityError:
            pass
        
        p1 = obter_produto_por_id(id1)
        assert p1 is not None and p1.nome == "Arroz"
        
        assert atualizar_produto(id1, 15, 6.0), "Atualização deveria funcionar"
        p1b = obter_produto_por_id(id1)
        assert p1b and p1b.quantidade == 15 and abs(p1b.preco - 6.0) < 1e-9
        
        assert not atualizar_produto(9999, 1, 1.0), "Atualização inexistente deveria falhar"
        assert not deletar_produto(9999), "Deletar inexistente deveria falhar"
        assert deletar_produto(id2), "Deletar existente deveria funcionar"
        assert len(listar_produtos()) == 1, "Deveria restar 1 item"
        
        for nome, qtd, preco in [("Açúcar", -1, 2.0), ("Sal", 1, -2.0)]:
            try:
                criar_produto(nome, qtd, preco)
                raise AssertionError(f"Valores negativos deveriam falhar")
            except sqlite3.IntegrityError:
                pass
        
        print("[TESTS] Todas as asserções passaram.")
    
    with_temp_db(_tests)

def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="CRUD de Estoque com SQLite")
    sub = parser.add_subparsers(dest="cmd")
    
    sub.add_parser("menu", help="Executa o menu interativo")
    
    p_add = sub.add_parser("add", help="Adiciona um produto")
    p_add.add_argument("--nome", required=True)
    p_add.add_argument("--quantidade", type=int, required=True)
    p_add.add_argument("--preco", type=float, required=True)
    p_add.set_defaults(func=cli_add)
    
    p_list = sub.add_parser("list", help="Lista produtos")
    p_list.set_defaults(func=cli_list)
    
    p_up = sub.add_parser("update", help="Atualiza produto")
    p_up.add_argument("--id", type=int, required=True)
    p_up.add_argument("--quantidade", type=int, required=True)
    p_up.add_argument("--preco", type=float, required=True)
    p_up.set_defaults(func=cli_update)
    
    p_del = sub.add_parser("delete", help="Deleta produto")
    p_del.add_argument("--id", type=int, required=True)
    p_del.set_defaults(func=cli_delete)
    
    sub.add_parser("test", help="Executa testes")
    
    return parser


def loop_menu() -> None:
    init_db()
    acoes = {
        "1": opcao_criar,
        "2": opcao_listar,
        "3": opcao_atualizar,
        "4": opcao_deletar
    }
    
    while True:
        limpar_tela()
        try:
            opc = menu()
        except RuntimeError as e:
            print(f"{e}\nUse os subcomandos CLI (add/list/update/delete/test).")
            break
        
        if opc == "0":
            print("\nAté mais! 👋")
            break
        elif opc in acoes:
            limpar_tela()
            acoes[opc]()
            pausar()
        else:
            print("\nOpção inválida.")
            pausar()


def run_demo() -> None:
    global DB_NAME
    demo_db_fd, demo_db = tempfile.mkstemp(prefix="estoque_demo_", suffix=".db")
    os.close(demo_db_fd)
    old = DB_NAME
    try:
        DB_NAME = demo_db
        init_db()
        a = criar_produto("Demo_Arroz", 5, 3.99)
        b = criar_produto("Demo_Feijao", 7, 7.49)
        print("[DEMO] Após criar 2 itens:")
        print_produtos(listar_produtos())
        atualizar_produto(a, 9, 4.29)
        print("\n[DEMO] Após atualizar:")
        print_produtos(listar_produtos())
        deletar_produto(b)
        print("\n[DEMO] Após deletar:")
        print_produtos(listar_produtos())
    finally:
        try:
            os.remove(demo_db)
        except OSError:
            pass
        DB_NAME = old

def main() -> None:
    parser = build_parser()
    args = parser.parse_args()
    
    if args.cmd == "test":
        run_tests()
    elif args.cmd in {"add", "list", "update", "delete"}:
        func = getattr(args, "func", None)
        if callable(func):
            func(args)
        else:
            parser.print_help()
    elif args.cmd == "menu" or (args.cmd is None and is_interactive()):
        loop_menu()
    else:
        print("Ambiente sem entrada interativa. Executando demonstração...\n")
        run_demo()

if __name__ == "__main__":
    main()
