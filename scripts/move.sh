#!/bin/bash

################################################################################
#
# move
# ----------------
# Compile and move recipes to their intended locations using cook-docs
#
# @author nιcнolaѕ wιlde, 0x08b7d7a3
# @date 02 Sep 2022
# @version 0.5.1
#
################################################################################

set -e
set -o pipefail

if ! command -v uv &> /dev/null; then
  echo "Error: 'uv' is not installed. Please install it to run Python scripts." >&2
  exit 1
fi

if ! command -v cook-docs &> /dev/null; then
  echo "Error: 'cook-docs' is not installed." >&2
  exit 1
fi

# https://stackoverflow.com/a/246128/1061279
DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" >/dev/null 2>&1 && pwd )"
SCRIPT_NAME=$(basename "${0}")
SCRIPT_VERSION="$(grep "# @version" "${0}" | sed 's/\# \@version //' | head -n1)"
SCRIPT_DESC="Compile and move recipes to their intended locations"
DEBUG=false
FORCE=false

readonly DIR
readonly SCRIPT_NAME
readonly SCRIPT_VERSION
readonly SCRIPT_DESC
readonly DEBUG

# shuck:disable=C003
source "${DIR}/lib/libbash"

function spell_check() {
  lb_infoln "Checking spelling"
  arr=()
  for path in "${@}"; do
    arr+=("${path}")
    s=$(get_new_markdown_path "${path}")
    s=$(realpath --relative-to="${ROOT_DIR}" "${s}")
    arr+=("${s}")
  done
  cd "${ROOT_DIR}"
  if command_exists typos; then
    uv run scripts/generate_typos_config.py || true
    for p in "${arr[@]}"; do
      typos --format brief "${p}" || true
    done
  elif command_exists npx; then
    npx -y spellchecker-cli -d "${ROOT_DIR}/dictionary.txt" -f "${arr[@]}" || true
  fi
}

function links_check() {
  lb_infoln "Checking links"
  if command_exists lychee; then
    for path in "${@}"; do
      s=$(get_new_markdown_path "${path}")
      s=$(realpath --relative-to="${ROOT_DIR}" "${s}")
      (cd "${ROOT_DIR}" && lychee --no-progress "${s}") || true
    done
  else
    lb_infoln "lychee not found, skipping links check"
  fi
}

function move_files(){
  recipe_path="${1}"
  test -f "${recipe_path}" || { printf "File does not exist, %s\n" "${recipe_path}"; exit 1; }
  lb_infoln "Compiling recipe with cook-docs"
  recipe_path=$(get_recipe_path "${recipe_path}")

  category=$(get_category "${recipe_path}")
  is_null "${category}" && printf "Could not get \`category\`\n" && exit 1

  new_markdown_path=$(get_new_markdown_path "${recipe_path}")
  test -d "${DOCS_PATH}/${category}" || mkdir -p "${DOCS_PATH}/${category}"

  local cook_docs_args=()
  if [ "${FORCE}" = true ]; then
    cook_docs_args+=("--force")
  fi

  cd "${ROOT_DIR}"

  # Single-pass compile: frontmatter, category tags, H1 titleEmoji, emojis, gram weights,
  # ingredient & step cross-links ([ingredient_aliases], canonical_alias_text, recipe references),
  # inline-admonition notes (note_style = "inline-admonition"), WebP conversion with native truncated
  # JPEG recovery, PNG optimization (optimize_png / optimize_png_level), merge, and zensical.toml nav sync
  cook-docs "${cook_docs_args[@]}" "${recipe_path}"
  test -f "${new_markdown_path}" || { printf "File does not exist, %s\n" "${new_markdown_path}"; exit 1; }

  if command_exists rumdl; then
    rumdl fmt "${new_markdown_path}" &>/dev/null || true
  fi

  if command_exists mdfm; then
    mdfm fmt "${new_markdown_path}" &>/dev/null || true
    mdfm check "${new_markdown_path}" || true
  fi
}

function main(){
  for path in "${@}"; do
    [ "${DEBUG}" = true ] && debug_print "${path}"
    do_checks "${path}"
    move_files "${path}"
  done
  spell_check "${@}"
  links_check "${@}"
}

if [ $# -eq 0 ]; then usage_error "${SCRIPT_NAME}"; fi

# https://www.jamescoyle.net/how-to/1774-bash-getops-example
# https://opensource.com/article/19/12/help-bash-program
while getopts ":fhv-" o; do
  # support long options: https://stackoverflow.com/a/28466267/519360
  if [ "${o}" = "-" ]; then
    o="${OPTARG%%=*}"
    OPTARG="${OPTARG#"$o"}"
    OPTARG="${OPTARG#=}"
  fi
  # shuck:disable=C135
  case "${o}" in
    f|force)   FORCE=true;;
    h|help)    show_help "${SCRIPT_NAME}" "${SCRIPT_DESC}";;
    v|version) show_version "${SCRIPT_NAME}" "${SCRIPT_VERSION}";;
    ??*)       usage_error "${SCRIPT_NAME}";;
    ?)         usage_error "${SCRIPT_NAME}";;
  esac
done
shift $((OPTIND-1))

main "$@"
