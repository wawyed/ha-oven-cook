import prettier from 'eslint-config-prettier';
import tseslint from 'typescript-eslint';

export default tseslint.config(
  { ignores: ['custom_components/', 'docs/_build/', '.superpowers/', 'node_modules/'] },
  ...tseslint.configs.recommended,
  prettier,
);
