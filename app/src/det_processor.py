import pandas as pd
from openai import OpenAI
import os
from dotenv import load_dotenv
import numpy as np

def read_spreadsheet(path):
    """Lê todas as abas da planilha Excel e retorna um dicionário de DataFrames"""
    try:
        return pd.read_excel(path, sheet_name=None, engine='openpyxl')
    except Exception as e:
        print(f"Erro ao ler planilha: {e}", flush=True)
        return None

def extract_course_data(df, sheet_name):
    """Extrai dados estruturados de cada aba baseado em padrões conhecidos"""
    course_data = []

    # Identifica o tipo de curso baseado no nome da aba
    if 'int' in sheet_name.lower():
        course_type = 'Integrado'
        year_pattern = r'1º|2º|3º|4º'
    elif 'sub' in sheet_name.lower():
        course_type = 'Subsequente'
        year_pattern = r'I|II|III|IV'
    else:
        course_type = 'Outro'
        year_pattern = None

    # Itera pelas linhas do DataFrame
    for index, row in df.iterrows():
        try:
            # Verifica se esta linha contém dados de disciplina
            # (adaptar conforme a estrutura real)
            if (pd.notna(row.get('Disciplina', '')) or
                pd.notna(row.get('Código', '')) or
                pd.notna(row.get('Turma', ''))):

                # Extrai período/ano baseado no padrão
                periodo = ''
                for col in df.columns:
                    cell_value = str(row.get(col, ''))
                    if year_pattern and row.search(year_pattern, cell_value):
                        periodo = cell_value
                        break

                course_data.append({
                    'SemestreLetivo': row.get('Semestre', '2023.2'),
                    'Matriz': sheet_name,
                    'CodigoChaveDaDisciplina': row.get('Código', ''),
                    'Turma': row.get('Turma', ''),
                    'CodigoOferta': row.get('Código Oferta', ''),
                    'PeriodoLetivoOferta': periodo,
                    'CHPPC': row.get('CHPPC', ''),
                    'CHPlanejada': row.get('CH Total', ''),
                    'CHLaboratorio': row.get('CH Lab', ''),
                    'Nome Disciplina': row.get('Disciplina', ''),
                    'Docente1': row.get('Docente', ''),
                    'Docente2': row.get('Docente 2', ''),
                    'Horários': format_schedules(row)  # Função auxiliar para formatar horários
                })
        except Exception as e:
            print(f"Erro ao processar linha {index}: {e}", flush=True)
            continue

    return course_data

def format_schedules(row):
    """Formata os horários baseado nos dados da linha"""
    schedules = []
    days = ['Segunda', 'Terça', 'Quarta', 'Quinta', 'Sexta', 'Sábado']

    for day in days:
        time_key = f'{day}'
        if time_key in row and pd.notna(row[time_key]):
            schedules.append(f"{day[:3]} {row[time_key]}")

    return '; '.join(schedules)

def gpt_processor(data):
    """Envia os dados para o GPT e retorna o resumo"""
    try:
        api_key = os.getenv('OPENAI_API_KEY')
        if not api_key:
            raise ValueError("OPENAI_API_KEY não encontrada")

        client = OpenAI(api_key=api_key)

        data_str = data.to_string(index=False)

        # Pré-processamento dos dados para melhor contexto
        # context = ""
        # for column in data.columns:
        #     context += f"{column}: {data[column].tolist()}\n"

        prompt = f"""
        Com base nos dados dessa planilha (todas as tabelas), gere outra planilha resumida com as seguintes colunas:
        SemestreLetivo | Matriz | CodigoChaveDaDisciplina | Turma | CodigoOferta | PeriodoLetivoOferta | CHPPC | CHPlanejada | CHLaboratorio | Nome Disciplina | Docente1 | Docente2 | Horários

        Dados:
        {data_str}

        Regras:
        1. Agrupe os horários por dia da semana
        2. Some o total de aulas por semana para cada turma
        3. Use formato claro e conciso
        4. Para horários, formate como "HH:MM-HH:MM"
        5. Para dias, use abreviações (Seg, Ter, Qua, Qui, Sex, Sáb)
        """

        response = client.chat.completions.create(
            model="gpt-3.5-turbo",
            messages=[
                {"role": "system", "content": "Você é um assistente especializado em análise de horários acadêmicos."},
                {"role": "user", "content": prompt}
            ],
            temperature=0.1,
            max_tokens=2000
        )

        print("response content", flush=True)
        print(response.choices[0].message.content, flush=True)

        return response.choices[0].message.content
    except Exception as e:
        print(f"Erro ao processar com GPT: {e}")
        return None

def gpt_answer_parser(answer):
    """Converte a resposta do GPT em formato tabular"""
    lines = answer.strip().split('\n')
    data = []

    for line in lines:
        # Remove marcadores de tabela se existirem
        if '|' in line:
            cells = [c.strip() for c in line.split('|') if c.strip()]
            if len(cells) >= 4:  # Pelo menos 4 colunas
                data.append(cells)
        elif line.count('\t') >= 3:  # Ou se for separado por tabulação
            cells = [c.strip() for c in line.split('\t') if c.strip()]
            data.append(cells)

    return data

def save(data, output_path):
    """Salva os dados processados em Excel"""
    if data and len(data) > 1:
        df = pd.DataFrame(data[1:], columns=data[0])
        df.to_excel(output_path, index=False)
        print(f"Arquivo salvo em: {output_path}")
    else:
        print("Dados insuficientes para salvar")

def main():
    # Configurações de caminho
    input_path = '/app/src/input/horarios.xlsx'
    output_path = '/app/src/output/resumo_horarios.xlsx'

    # Carregar variáveis de ambiente
    load_dotenv('/app/.env')

    # Verificar se a chave API está disponível
    if not os.getenv('OPENAI_API_KEY'):
        print("Erro: OPENAI_API_KEY não encontrada nas variáveis de ambiente")
        return

    # Processamento
    print("Lendo planilha...")
    df = read_spreadsheet(input_path)

    if df is not None:
        print("Processando com GPT...")
        resume = gpt_processor(df)

        if resume:
            print("Resposta do GPT recebida. Processando...", flush=True)
            print(f"Conteúdo bruto: {resume}", flush=True)
            processed_data = gpt_answer_parser(resume)
            if processed_data:
                save(processed_data, output_path)
            else:
                print("Falha ao parsear a resposta do GPT", flush=True)
            print("Processamento concluído!")
        else:
            print("Falha no processamento com GPT")
    else:
        print("Falha na leitura da planilha")

if __name__ == "__main__":
    main()
