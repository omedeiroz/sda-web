import re
from playwright.sync_api import sync_playwright
import os


def processar_download(page, documento, label_aba, documentos_lista):
    page.get_by_role("link", name=label_aba, exact=True).click()
    
    if documento == 'P12':
        div = page.locator("tr").filter(has=page.locator(f"div[data-render-xpath*='{documento}']")).first
    else: 
        div = page.locator("div.bz-form-old-item").filter(has=page.locator(f"label:text-is('{documento}')"))
    
    if not div.is_visible():
        return False
    
    itens = div.locator("li[data-id]").all()    
    maior_id = -1
    elemento_clique = None

    for item in itens:
        current_id = int(item.get_attribute("data-id") or -1)
        if current_id > maior_id:
            maior_id = current_id
            elemento_clique = item.locator("a.bz-file-name")

    if elemento_clique:
        try:                
            elemento_clique.scroll_into_view_if_needed()

            try:
                with page.expect_download(timeout=5000) as download_info:
                    elemento_clique.click(timeout=3000)
            except:
                with page.expect_download(timeout=5000) as download_info:
                    elemento_clique.evaluate("el => el.click()")
            
            download = download_info.value
            nome = download.suggested_filename
            if not nome.lower().endswith('.pdf'): nome += ".pdf"
            
            caminho = os.path.join(os.getcwd(), nome)
            download.save_as(caminho)
            
            print(f"[{label_aba}] {documento} baixado com sucesso!")
            documentos_lista.remove(documento)
            return True
        except Exception as e:
            print(f"Erro no download de {documento}: {e}")
    return False

def baixar_bizagi(cd_projeto,documentos):
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False, slow_mo=1000)
        page = browser.new_page()
        
        page.goto('https://pesquisaavaliacao-caed.bizagi.com')

        try: # try para fazer login
            
            page.fill('input[name="username"]', 'oped')
            page.fill('input[name="password"]', 'Oped@2026')

            page.click('button[type="button"]')

            page.wait_for_load_state("networkidle")

        except Exception as e:
            print(f"Erro ao tentar fazer login: {e}")
            page.screenshot(path="erro_login.png")
            
        try: # try para fazer login
            page.click('li[id="menuListQueries"]')
            page.locator('span', has_text="Aplicação").click()
            page.locator('span', has_text="Consulta Subprograma").click()
            page.fill('input[class="ui-bizagi-render-numeric"]', cd_projeto)
            page.click('button[id="submit-for-search"]')
            linha_do_projeto = page.locator("tr").filter(has=page.locator("span", has_text=str(cd_projeto))).first
            
            botao_resumo = linha_do_projeto.locator('i[title="Visualizar Resumo"]')
            botao_resumo.wait_for(state="visible", timeout=5000)
            
            # Clica no botão da linha correta
            botao_resumo.click()
            
            page.locator('label', has_text="Documentação").click()
                        
            page.wait_for_load_state("networkidle")

        except Exception as e:
            print(f"Erro ao tentar clicar no subprograma: {e}")
            page.screenshot(path="erro_consulta.png")

        try:
            for documento in documentos[:]:
                print(f"Processando: {documento}")
                
                # Tenta na aba EP's primeiro
                sucesso = processar_download(page, documento, "EP's", documentos)
                
                # Se não achou/baixou na EP's, tenta na aba P's
                if not sucesso:
                    sucesso = processar_download(page, documento, "P's", documentos)
                    
                if not sucesso:
                    print(f"Aviso: {documento} não foi encontrado em nenhuma das abas.")

        except Exception as e:
            print(f"Erro crítico no loop: {e}")
            page.screenshot(path="erro_geral.png")
                            
        browser.close()


if __name__ == "__main__":
    baixar_bizagi('2274',['EP01'])#','EP02','EP03','EP04','EP05','P06','P08','P11','P12','P13'])
