import logging
import re
from collections import Counter
from urllib.parse import urljoin

import requests_cache
from bs4 import BeautifulSoup
from tqdm import tqdm

from configs import configure_argument_parser, configure_logging
from constants import (
    BASE_DIR,
    EXPECTED_STATUS,
    MAIN_DOC_URL,
    PEP_URL,
)
from exceptions import ParserFindTagException
from outputs import control_output
from utils import find_tag, get_response


def whats_new(session):
    whats_new_url = urljoin(MAIN_DOC_URL, 'whatsnew/')

    response = get_response(session, whats_new_url)
    if response is None:
        return None

    soup = BeautifulSoup(response.text, 'lxml')

    sections_by_python = soup.select(
        'section#what-s-new-in-python li.toctree-l1'
    )

    results = [
        ('Ссылка на статью', 'Заголовок', 'Редактор, автор')
    ]

    for section in tqdm(sections_by_python):
        version_a_tag = find_tag(section, 'a')
        href = version_a_tag.get('href')
        if href is None:
            logging.warning(
                'В ссылке на описание версии Python отсутствует href'
            )
            continue
        if not href.startswith('3.'):
            continue
        version_link = urljoin(whats_new_url, href)

        response = get_response(session, version_link)
        if response is None:
            continue

        soup = BeautifulSoup(response.text, 'lxml')

        h1 = find_tag(soup, 'h1')
        dl = find_tag(soup, 'dl')

        dl_text = dl.text.replace('\n', ' ')

        results.append(
            (version_link, h1.text, dl_text)
        )

    return results


def latest_versions(session):
    response = get_response(session, MAIN_DOC_URL)
    if response is None:
        return None

    soup = BeautifulSoup(response.text, 'lxml')

    sidebar = find_tag(
        soup,
        'div',
        {'class': 'sphinxsidebarwrapper'}
    )

    ul_tags = sidebar.find_all('ul')

    for ul_tag in ul_tags:
        if 'All versions' in ul_tag.text:
            a_tags = ul_tag.find_all('a')
            break
    else:
        raise ParserFindTagException(
            'Не найден список версий Python'
        )

    results = [
        ('Ссылка на документацию', 'Версия', 'Статус')
    ]

    pattern = r'Python (?P<version>\d\.\d+) \((?P<status>.*)\)'

    for a_tag in a_tags:
        link = a_tag.get('href')
        if link is None:
            logging.warning(
                'В ссылке на документацию Python отсутствует href'
            )
            continue
        text_match = re.search(pattern, a_tag.text)

        if text_match is not None:
            version, status = text_match.groups()
        else:
            version, status = a_tag.text, ''

        results.append(
            (link, version, status)
        )

    return results


def download(session):
    downloads_url = urljoin(MAIN_DOC_URL, 'download.html')

    response = get_response(session, downloads_url)
    if response is None:
        return None

    soup = BeautifulSoup(response.text, 'lxml')

    main_tag = find_tag(
        soup,
        'div',
        {'role': 'main'}
    )
    table_tag = find_tag(
        main_tag,
        'table',
        {'class': 'docutils'}
    )

    archive_tag = table_tag.find(
        'a',
        {'href': re.compile(r'pdf-a4\.zip$')}
    )

    if archive_tag is None:
        archive_tag = find_tag(
            table_tag,
            'a',
            {'href': re.compile(r'\.zip$')}
        )

    archive_href = archive_tag.get('href')
    if archive_href is None:
        raise ParserFindTagException(
            'В ссылке на архив документации отсутствует href'
        )

    archive_url = urljoin(downloads_url, archive_href)
    filename = archive_url.split('/')[-1]

    downloads_dir = BASE_DIR / 'downloads'
    downloads_dir.mkdir(exist_ok=True)
    archive_path = downloads_dir / filename

    archive_response = get_response(session, archive_url)
    if archive_response is None:
        return None

    with open(archive_path, 'wb') as file:
        file.write(archive_response.content)

    logging.info(
        f'Архив был загружен и сохранён: {archive_path}'
    )


def get_pep_status(soup):
    status_tag = next(
        (
            tag
            for tag in soup.find_all('dt')
            if tag.get_text(strip=True).rstrip(':') == 'Status'
        ),
        None
    )

    if status_tag is None:
        raise ParserFindTagException(
            'На странице PEP не найдено поле Status'
        )

    status_value_tag = status_tag.find_next_sibling('dd')

    if status_value_tag is None:
        raise ParserFindTagException(
            'На странице PEP не найдено значение поля Status'
        )

    return status_value_tag.get_text(' ', strip=True)


def pep(session):
    response = get_response(session, PEP_URL)
    if response is None:
        return None

    soup = BeautifulSoup(response.text, 'lxml')

    numerical_index = find_tag(
        soup,
        'section',
        {'id': 'numerical-index'}
    )

    status_counter = Counter()
    mismatch_messages = []

    pep_rows = numerical_index.select('tbody tr')

    for row in tqdm(pep_rows):
        columns = row.find_all('td')

        if len(columns) < 2:
            continue

        first_column_text = columns[0].get_text(strip=True)
        pep_link = columns[1].find('a')

        if pep_link is None:
            continue

        pep_number = pep_link.get_text(strip=True)

        if pep_number == '0':
            continue

        pep_href = pep_link.get('href')
        if pep_href is None:
            logging.warning(
                'В ссылке на страницу PEP отсутствует href'
            )
            continue

        pep_url = urljoin(PEP_URL, pep_href)

        response = get_response(session, pep_url)
        if response is None:
            continue

        pep_soup = BeautifulSoup(response.text, 'lxml')
        pep_status = get_pep_status(pep_soup)

        status_counter[pep_status] += 1

        preview_status = first_column_text[1:]
        expected_statuses = EXPECTED_STATUS.get(
            preview_status,
            ()
        )

        if pep_status not in expected_statuses:
            expected_statuses_list = list(expected_statuses)
            mismatch_messages.append(
                f'{pep_url}\n'
                f'Статус в карточке: {pep_status}\n'
                f'Ожидаемые статусы: '
                f'{expected_statuses_list}'
            )

    if mismatch_messages:
        mismatch_log = '\n'.join(mismatch_messages)
        logging.info(
            'Несовпадающие статусы:\n%s',
            mismatch_log
        )

    results = [('Статус', 'Количество')]
    results.extend(status_counter.items())
    results.append(
        ('Total', sum(status_counter.values()))
    )

    return results


MODE_TO_FUNCTION = {
    'whats-new': whats_new,
    'latest-versions': latest_versions,
    'download': download,
    'pep': pep,
}


def main():
    configure_logging()
    logging.info('Парсер запущен!')

    arg_parser = configure_argument_parser(
        MODE_TO_FUNCTION.keys()
    )
    args = arg_parser.parse_args()

    logging.info(
        f'Аргументы командной строки: {args}'
    )

    session = requests_cache.CachedSession()

    if args.clear_cache:
        session.cache.clear()

    parser_mode = args.mode
    results = MODE_TO_FUNCTION[parser_mode](session)

    if results is not None:
        control_output(results, args)

    logging.info('Парсер завершил работу.')


if __name__ == '__main__':
    main()
