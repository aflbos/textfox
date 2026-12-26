
```
   __            __  ____          
  / /____  _  __/ /_/ __/___  _  __
 / __/ _ \| |/_/ __/ /_/ __ \| |/_/
/ /_/  __/>  </ /_/ __/ /_/ />  <  
\__/\___/_/|_|\__/_/  \____/_/|_|  
```

_a firefox theme for the tui enthusiast_

![Textfox on Waterfox with an expanded tree tab sidebar, toolbar and status bar](misc/waterfox-tree-tabs.png)

| Feature | What it needs |
| --- | --- |
| Terminal-style frames, density, native horizontal and vertical tabs | Textfox CSS in Firefox or Waterfox |
| Styled status bar and tree tabs | Textfox CSS and the corresponding Waterfox features enabled |
| Textfox appearance controls in the Sine panel | The local Sine mod |
| Tree-aware tab movement, drop markers, tree colors, and sharper pinned favicons | The local Sine mod with JavaScript enabled |

Use the [Waterfox Sine instructions](#waterfox-sine-mod) for the full fork
experience or [Installation](#installation) for CSS-only and Nix options.

See the [compatibility matrix, benchmarks and release procedure](MAINTENANCE.md).

## Waterfox Sine mod

Os scripts do Sine rodam com os privilégios do navegador. Confira a origem e
a revisão antes de ativar JavaScript. Para investigar incompatibilidades,
crie a preferência booleana `textfox.diagnostics` em `about:config`, defina
`true`, reinicie e filtre por `[Textfox]` no Console do navegador. O padrão é
desligado. As mensagens locais indicam recursos indisponíveis sem registrar
URLs, títulos, caminhos ou exceções. Redefina a preferência após o teste.

### Instalação pelo painel do Sine

1. No Waterfox com o Sine instalado, abra **Configurações → Sine**.
2. No campo de instalação por repositório, digite `aflbos/textfox` e clique em
   **Install**.
3. Confira se **textfox (Waterfox)** aparece como ativo e reinicie o Waterfox.

Se você instalou **textfox (Waterfox)** antes pelo script, guarde suas alterações
em `chrome/config.css` e `chrome/content-config.css` dentro da pasta do mod e remova a cópia local pelo Sine
antes de instalar pelo painel. As duas instalações usam o mesmo identificador.
Você pode reaplicar suas alterações depois da instalação. Guarde cópias dos dois
arquivos, pois as atualizações pelo Sine substituem os arquivos do mod.
Se houver uma outra entrada **textfox** ativa, desative-a para evitar estilos
sobrepostos. O Sine baixa a branch `main` do GitHub ao instalar.

Para usar os recursos de JavaScript deste mod, habilite `sine.allow-unsafe-js`
em `about:config` e reinicie o Waterfox.

### Instalação local e configuração

> [!NOTE]
> **Edição Waterfox** (branch `main` deste fork). Fork pessoal do textfox ajustado para o
> Waterfox e carregado como mod local do [Sine](https://github.com/CosmoCreeper/Sine).
>
> - `chrome/waterfox.css`: estilo textfox para a barra de status do Waterfox
>   (`#status-bar`), para as abas em árvore (seta e botão de nova aba) e para a
>   área "tools" da barra lateral (título no lugar com a barra retraída, ícones
>   distribuídos com ela expandida).
>   Variáveis novas em `defaults.css`: `--tf-statusbar-margin` e `--tf-statusbar-padding`.
> - `chrome/config.css` contém as variáveis pessoais e importa `preset.css`,
>   que aplica as regras específicas da interface e acompanha o tema ativo.
>   Mantenha as personalizações da interface em `config.css`. O instalador atualiza
>   `preset.css` junto com o restante do tema.
>   O instalador local preserva os dois arquivos pessoais nas atualizações.
>   Para manter ajustes antigos da nova aba, copie apenas as variáveis desejadas
>   (fonte, borda, arredondamento e logo) para o bloco `:root` de
>   `chrome/content-config.css`. O arquivo antigo continua valendo na interface.
>   Evite importar `config.css` nas páginas de conteúdo.
> - Cores com o [Adaptive Tab Bar Colour](https://addons.mozilla.org/firefox/addon/adaptive-tab-bar-colour/):
>   a extensão aplica um tema derivado de cada página, e `preset.css` usa duas
>   cores desse tema. Ajuste-as no "Theme builder" da extensão:
>
>   | Cor no textfox | Theme builder | Cor do tema |
>   | --- | --- | --- |
>   | Contorno normal (`--tf-border`) | URL bar → Border | `toolbar_field_border` |
>   | Destaque ao passar o mouse, aba selecionada e títulos (`--tf-accent`) | Selected tab → Border | `tab_line` |
>
>   Cada valor é somado ao Background do mesmo cartão e clareia a cor da página
>   (escurece no modo claro). O fundo do textfox vem de Tab bar → Background, então
>   o contorno só aparece se o seu valor ficar acima desse. Para o destaque se
>   distinguir, use em Selected tab → Border um valor maior que o de
>   URL bar → Border.
>   Se o tema não definir `toolbar_field_border`, o contorno volta a usar
>   uma mistura da cor de fundo com a dos ícones. O destaque usa a cor dos
>   ícones quando o tema não fornece `tab_line`.
> - Feche o Waterfox antes de instalar, atualizar ou remover o mod. Com o Sine
>   já instalado, use o comando abaixo para instalar ou atualizar no perfil
>   padrão. Se houver mais de um perfil padrão, indique o caminho do perfil
>   com `-ProfilePath "C:\caminho\do\perfil"`.
>
>   ```powershell
>   powershell -ExecutionPolicy Bypass -File tools\install-sine.ps1
>   ```
>
>   O script valida o registro do Sine antes de trocar os arquivos. Ele instala
>   o mod em `chrome\sine-mods\textfox-waterfox`, desliga as atualizações
>   automáticas para essa cópia e ativa o mod na primeira instalação.
>   Atualizar ou reinstalar uma versão anterior preserva o estado de ativação
>   registrado pelo Sine. Se o mod estiver desativado, reative-o pelo painel
>   quando desejar. O instalador só desabilita o textfox original quando
>   a cópia local fica ativa.
>   Nas atualizações, o script mantém o `chrome\config.css` editado e
>   substitui as cópias que ainda correspondem ao padrão registrado. Na
>   primeira atualização de uma instalação antiga, o script conserva o
>   arquivo existente. Para voltar ao padrão e receber suas próximas
>   atualizações, copie `textfox-waterfox\.textfox-default-config.css` para
>   `textfox-waterfox\chrome\config.css` com o Waterfox fechado.
>   Ao reordenar abas na mesma janela, o Textfox mostra uma linha no destino.
>   Nas abas em árvore, arraste normalmente para reordenar. Para soltar como
>   filha, segure Shift sobre o centro da aba de destino até aparecer um contorno.
>   Na faixa de abas da mesma janela, soltar uma aba de árvore fora de um
>   destino válido com Shift cancela o movimento.
>   Também é possível vincular uma aba existente com **Tornar filha de**, no menu
>   de contexto da aba.
>   Clique com o botão direito em uma aba filha e escolha **Subir um nível**
>   para colocá-la logo depois do ramo da aba pai. Se o pai já for uma raiz,
>   a aba se torna independente. **Desvincular da aba pai** leva a aba direto
>   para a raiz, depois da árvore de origem. Para escolher a posição, segure
>   **Alt** enquanto arrasta a aba filha e solte entre árvores na mesma janela
>   e no mesmo grupo. Solte o mouse antes de soltar Alt. Os três comandos
>   levam todas as descendentes junto, inclusive quando o ramo está recolhido.
>   Na grade de fixadas, a linha acompanha a posição entre blocos e fileiras.
>   Para mover sem arrastar, clique com o botão direito na aba e abra
>   **Mover aba**. Os comandos de uma posição movem a aba entre suas irmãs e levam
>   junto as filhas, quando houver. Nas fixadas, seguem a ordem da grade.
>   Na aba ativa, use **Ctrl+Shift+Page Up** ou **Ctrl+Shift+Page Down** para
>   mover uma posição na mesma ordem.
>   Os atalhos, os comandos do menu e a interação com as setas da árvore
>   usam scripts locais e requerem que o Sine permita JavaScript
>   dos mods locais (`sine.allow-unsafe-js`). A instalação mantém essa
>   preferência do navegador.
>   A grade de abas fixadas também usa um script local para escolher favicons
>   de maior resolução no cache do navegador. Quando a imagem maior está
>   disponível, ela é usada na barra lateral expandida. Essa consulta é local
>   e é desativada em janelas privativas.
> - No painel do Sine, abra as preferências do mod **textfox (Waterfox)** para
>   ajustar a densidade, o tamanho da fonte, a espessura e os cantos das
>   molduras. Na densidade compacta, janelas com até 540 px CSS de altura
>   ocultam os títulos das áreas e reduzem o espaço vertical das molduras
>   da navegação, da página e da barra de status.
>   Também é possível ocultar os títulos e os atalhos da barra lateral
>   e desativar as animações do Textfox. Os menus de contexto mantêm os cantos
>   retos. As ações da barra de endereços ficam em um controle separado dos
>   indicadores de proteção e contêiner. Nas versões em que o escudo e o cadeado
>   formam um único ícone, ocultar os indicadores remove esse ícone nas páginas
>   seguras. Os avisos de conexão não segura, de certificado e de vazamento de
>   dados continuam visíveis. A barra de status pode ser exibida sem
>   moldura e sem título, com os controles e o texto de status disponíveis.
>   Com as abas em árvore e a lateral expandida, as guias contínuas seguem o
>   recuo de cada nível. Elas podem usar a cor da árvore, usar a cor de destaque
>   do Textfox ou ficar ocultas. Os títulos
>   podem ser ocultados por área, e a opção geral continua ocultando todos.
>   Com a barra retraída, as setas mostram quais abas têm filhas, as guias
>   contínuas ligam cada pai às filhas visíveis e o número indica quantas
>   estão recolhidas.
>   Clique na seta para abrir ou recolher o ramo pela própria barra retraída.
>   O Textfox escolhe uma cor para as guias, os contornos e o marcador de cada
>   árvore. Use **Cor da árvore** no menu de contexto de uma aba do ramo para
>   personalizar a cor. A escolha acompanha a raiz na sessão.
>   Em **Cores por área**, menus de contexto, barra lateral e barra de status
>   podem usar o padrão do Textfox, cores neutras ou as cores do tema ativo.
>   Com o Adaptive Tab Bar Colour, as duas primeiras áreas usam suas cores
>   de pop-up e lateral, respectivamente. A barra de status usa as cores
>   da barra de ferramentas.
>   As escolhas ficam no perfil do navegador e são mantidas quando o
>   instalador atualiza o mod. Regras personalizadas em `config.css` têm
>   precedência sobre essas opções.
> - Para remover o mod local:
>
>   ```powershell
>   powershell -ExecutionPolicy Bypass -File tools\install-sine.ps1 -Uninstall
>   ```
>
>   A remoção afeta apenas o mod local. Para voltar ao textfox original,
>   reative-o no painel do Sine.
> - Se a instalação, atualização ou remoção for interrompida, feche o Waterfox
>   e repita o comando com o mesmo perfil e `-ModId`. Para cancelar uma primeira
>   instalação incompleta, use `-Uninstall`. Preserve o arquivo `.pending-<ModId>`
>   na pasta de backups até a retomada. O instalador confere os comprovantes,
>   restaura o pacote anterior se a troca não terminou e lê o registro atual.
>   Só restaura um `mods.json` ausente se o backup corresponder à operação.
> - A pasta `chrome\textfox-sine-backups` guarda um diretório por operação, com
>   o registro anterior em `mods.json` e o pacote substituído em `previous/`,
>   quando ele existia. Se precisar recuperar uma versão, feche o Waterfox e
>   use esses arquivos para restaurar a pasta e a entrada do mod. Preserve
>   as alterações posteriores dos outros mods no registro.
> - Atualizações do textfox original: `git fetch upstream && git merge upstream/main`
>   na `main`. O remoto `upstream` aponta para
>   [adriankarlen/textfox](https://github.com/adriankarlen/textfox); `origin` é este fork.

## Upstream Firefox previews

![Original Textfox with vertical tabs](misc/vertical-tabs.png)

![Original Textfox with horizontal tabs](misc/horizontal-tabs.png)

> [!NOTE]
> The color scheme used in the pictures is [Rosé Pine Moon](https://github.com/rose-pine/firefox).
> `textfox` tries to not hard code any colors, [Firefox Color extension](https://addons.mozilla.org/en-US/firefox/addon/firefox-color/) is the
> recommended approach to coloring Firefox with `textfox`.

## Installation

In Waterfox, choose Nova, Proton or Photon in **Settings → Appearance**.
Textfox uses the active browser palette and leaves **Website appearance** under
Waterfox's control. To re-enable Nova after an older manual installation,
remove the line that sets `browser.nova.enabled` from the profile's `user.js`,
restart Waterfox, then select Nova in Settings.
Context menus and submenus use square corners at every theme rounding setting.

### Installation script

1. Download or clone the repo and close Firefox.
2. Run `bash tf-install.sh` and enter the profile path, or pass the path as
   an argument.

The script installs the theme in the profile's `chrome/textfox/` directory.
It creates `chrome/userChrome.css` and `chrome/userContent.css` as imports
of that package. It offers to add `user.js` if the profile has none.
Installation needs `sha256sum` or `shasum` to verify the package file list.
If you accept the preference file, the script also checks its three required
settings with `awk`. Existing preferences are left alone. If validation fails,
retry from a complete checkout or a freshly extracted verified ZIP.

If a first installation finds a stylesheet at either entry point, it stops.
This also covers older textfox installations that placed the full CSS in
`chrome/`. Review and save the existing entry points before migrating, or
use the manual instructions to combine styles. On subsequent updates, the
script updates `chrome/textfox/config.css` when it matches the previously
installed default. It keeps personal edits and archives the previous package
under `chrome/textfox-backups/`. After an abrupt interruption, run the
installer again on the same machine. It checks the recorded process, recovers
missing managed files from a marked backup and stops on conflicts. For unknown
locks, check that no installer is running and review the backup before moving
the stale lock aside. Avoid simultaneous updates from different machines.

### Manual

1. Download the files
2. Go to `about:profiles`
3. Find the names of target profiles (ex: `Profile: Default`)
4. Open the profile's root directory
5. Copy the repository's `chrome` directory to `<profile>/chrome/textfox`.
   At the beginning of `<profile>/chrome/userChrome.css` and
   `<profile>/chrome/userContent.css`, add
   `@import url("textfox/userChrome.css");` and
   `@import url("textfox/userContent.css");` respectively. Keep any existing
   `@charset` rule first. Create the entry files if they are missing.
6. Apply the preferences from `user.js`. If the profile already has a
   `user.js`, add the desired preferences to it.
7. Restart Firefox.

> [!IMPORTANT]
> Textfox follows the browser's tab orientation by default. If you use an extension
> for tabs, set `--tf-display-horizontal-tabs` to `none` in your `config.css`. See
> [CSS configurations](#css-configurations) for more info.

> [!NOTE]
> If you don't want to use the provided user.js, please read through it and
> apply the settings in `about:config` manually. These are needed for the css to
> work.

### Nix

This repo includes Home Manager and NixOS modules. Home Manager links the
stylesheets and generates `config.css` from `textfox.config`. List the Home
Manager profile keys in `textfox.profiles`. For example, if
`programs.firefox.profiles.work.path = "abc.work"`, use `"work"` in the
list. Textfox installs in `abc.work/chrome`. The profile's `userChrome`
and `userContent` styles load after the theme and can be inline CSS or Nix
file paths.

Both Nix modules apply `textfox.config.icons` to Firefox preferences. Explicit
Home Manager profile settings take precedence. Use the profile's `userContent`
or the wrapper's `extraUserContent` for site-specific styles.

Remove `textfox.config.tabs.vertical.enable` from existing configurations.
Textfox follows the browser's tab orientation. Home Manager users can set
`programs.firefox.profiles.<name>.settings."sidebar.verticalTabs"` to manage
the orientation declaratively.

The NixOS wrapper installs two generated entry files in the Firefox profile.
It updates its own unedited files and keeps other files in `chrome/`. If it
encounters existing or edited entry files, it skips the update and logs the
conflict in the Browser Console. To migrate a legacy profile, close Firefox,
review and save the two existing entry files, then move them aside and launch
the wrapper. Put additional rules in `textfox.extraUserChrome` and
`textfox.extraUserContent`.

On first installation the wrapper reserves each missing file exclusively
and publishes its contents through a safe output stream. A retry can finish
a reservation only if the exact placeholder comment and its matching
`.textfox-nix-<filename>.pending` directory both remain. Empty files are
preserved even with a marker. For an old empty reservation, review the
conflict and move the file aside with Firefox closed to allow installation.
Both updates are staged before publication. If the second rename fails,
AutoConfig attempts to restore the previous managed sheet or remove its
unchanged first publication on a fresh install. A
`.textfox-nix-pair.pending` directory identifies an interrupted pair for
reconciliation at startup. A conflict with local edits still stops the update.

On Linux, `nix flake check --no-update-lock-file` builds the wrapped Firefox
with the NixOS module enabled in a test configuration. Use `nix build .#default`
to build the standalone stylesheet package. Textfox pins Nixpkgs 26.05 for
the wrapper and preserves the existing Linux and macOS package targets.
To call the wrapper directly from another flake on
x86-64 Linux, use `textfox.lib.wrapTextfox.x86_64-linux pkgs.firefox-unwrapped { }`.

To enable the module, add the repo as a flake input, import the module, and enable textfox.

<details><summary>Install using your home-manager module defined within your `nixosConfigurations`:</summary>

```nix

  # flake.nix

  {

      inputs = {
         # ---Snip---
         home-manager = {
           url = "github:nix-community/home-manager";
           inputs.nixpkgs.follows = "nixpkgs";
         };

         textfox.url = "github:aflbos/textfox";
         # ---Snip---
      };

      outputs = {nixpkgs, home-manager, ...} @ inputs: {
          nixosConfigurations.HOSTNAME = nixpkgs.lib.nixosSystem {
            specialArgs = { inherit inputs; };
            modules = [
            home-manager.nixosModules.home-manager
              {
               # Must pass in inputs so we can access the module
                home-manager.extraSpecialArgs = {
                  inherit inputs;
                };
              }
           ];
        };
     };
  }
```
```nix

# home.nix

imports = [ inputs.textfox.homeManagerModules.default ];

textfox = {
    enable = true;
    # Use the keys from programs.firefox.profiles.
    profiles = ["profile_1" "profile_2"];
    config = {
        # Optional config
    };
};
```
</details>

<details><summary>Install using `home-manager.lib.homeManagerConfiguration`:</summary>

```nix

  # flake.nix

  {
    inputs = {
       # ---Snip---
       home-manager = {
         url = "github:nix-community/home-manager";
         inputs.nixpkgs.follows = "nixpkgs";
       };

       textfox.url = "github:aflbos/textfox";
       # ---Snip---
    };

    outputs = {nixpkgs, home-manager, textfox, ...}: {
        homeConfigurations."user@hostname" = home-manager.lib.homeManagerConfiguration {
            pkgs = nixpkgs.legacyPackages.x86_64-linux;

            modules = [
                textfox.homeManagerModules.default
                # ...
            ];
        };
    };
  }
```
  ```nix

  # home.nix

  textfox = {
      enable = true;
      # Use the keys from programs.firefox.profiles.
      profiles = ["profile_1" "profile_2"];
      config = {
          # Optional config
      };
  };
  ```
</details>

<details><summary>Configuration options:</summary>

All configuration options are optional and can be set as this example shows (real default values [can be found below](#defaults)):

```nix

  textfox = {
      enable = true;
      # Use the keys from programs.firefox.profiles.
      profiles = ["profile_1" "profile_2"];
      config = {
        background = {
          color = "#123456";
        };
        border = {
          color = "#654321";
          width = "4px";
          transition = "1.0s ease";
          radius = "3px";
        };
        displayWindowControls = true;
        displayNavButtons = true;
        density = "comfortable";
        animation.duration = "0ms";
        displayUrlbarIndicators = true;
        displayUrlbarIcons = true;
        displaySidebarTools = false;
        displayTitles = false;
        newtabLogo = "Textfox\nA second line with \"quotes\" and a backslash \\";
        font = {
          family = "Fira Code";
          size = "15px";
          accent = "#654321";
        };
        tabs = {
          horizontal.enable = true;
        };
        navbar = {
          margin = "8px 8px 2px";
          padding = "4px";
        };
        bookmarks = {
          alignment = "left";
        };
        icons = {
          toolbar.extensions.enable = true;
          context.extensions.enable = true;
          context.firefox.enable = true;
        };
        textTransform = "uppercase";
        extraConfig = "/* custom css here */";
      };
  };
```
</details>

## Uninstallation

For a Sine installation, use `tools\install-sine.ps1 -Uninstall` as described
in the Waterfox section above.

### Uninstall script

Close Firefox and run `bash tf-uninstall.sh`. The script archives the managed
package and its untouched entry files in `chrome/textfox-backups/`. It also
archives `user.js` if the installer created it and its contents are unchanged.
If you edited an entry file, remove any remaining textfox import from it
manually. For a legacy layout without a managed package, follow the manual
instructions below.

### Manual

1. Use `about:profiles` to locate the profile, then close Firefox.
2. Remove the textfox imports from the entry files. Move the textfox package
   out of `chrome/`, keeping files that belong to other customizations.
3. For older layouts, identify the textfox files before moving them. Compare
   any previous `chrome-YYYYMMDD_HHMMSS.bak` backup with the active profile
   and restore only the files you need.
4. Revert the textfox preferences you added, as needed. Restart Firefox.

## Customization

The icon configuration utilizes code that is originally from ShyFox, therefore
the same settings are used (these can be set in about:config).
| Setting | true | false (default) |
| -------------------------------------- | --------------------------------------------------------------------- | ------------------------- |
| `shyfox.enable.ext.mono.toolbar.icons` | Supported extensions get monochrome icons as toolbar buttons | Standard icons used |
| `shyfox.enable.ext.mono.context.icons` | Supported extensions get monochrome icons as context menu items | Standard icons used |
| `shyfox.enable.context.menu.icons` | Many context menu items get icons | No icons in context menus |

### CSS configurations
The theme ships with a `defaults.css`. Its values can be overridden in
`config.css` next to it. In a Bash or manual installation, both files are in
`<profile>/chrome/textfox/`.

Only the browser UI imports `config.css`. The shipped copy imports `preset.css`.
For internal pages use the scoped `:root` in [content-config.css](chrome/content-config.css).
The Bash and local Sine installers keep this separate file across updates.
When upgrading, copy any personal font, rounding, border width and logo variables
you want on internal pages into that block. Legacy selectors stay in the browser UI.
Nix generates both configurations from the same options without the fork preset.

#### Defaults

See the [complete list of CSS defaults](chrome/defaults.css) and the
[generated Nix options](nix/modules/options.nix). The fork's
[config.css](chrome/config.css) overrides some of these values. For instance,
to keep browser indicators visible and disable theme animation, use this
inside the browser UI document block in your installed configuration.

```css
:root {
  --tf-display-urlbar-indicators: initial;
  --tf-animation-duration: 0ms;
}
```

### Changing the new tab logo

For CSS installations set `--tf-newtab-logo` inside the `:root` block in `content-config.css`.

In Nix, supply plain text with actual line breaks or `\n` in a double-quoted
string. The module escapes quotes, backslashes and line breaks for CSS.

The new tab logo can be any string you want, to create a string with line breaks
add a `\A` at every line break, also make sure to break any backslashes, eg. if
you want a `\`, you need to write `\\`. I used [this tool](https://www.patorjk.com/software/taag/#p=display&f=Slant&t=textfox)
to create the current logo.

Wanna hide the logo? Simply pass an empty string as the logo.

### Recipes

Here are some example changes that you can do to achieve different looks.

#### Compact or comfortable spacing

Textfox follows the browser's Compact, Normal and Touch settings by default.
To override the browser setting, set `--tf-density` in `config.css` to `0.75`
for compact spacing, `1` for standard or `1.25` for comfortable. This adjusts spacing
around the address bar, tabs, sidebar tools and status bar independently of
`--tf-font-size`.

```css
:root {
  --tf-density: 0.75;
}
```

With Home Manager or NixOS, set `textfox.config.density` to `"compact"`,
`"standard"` or `"comfortable"` to override the default `"browser"`.

#### Swap positions of tabs and window controls when using horizontal tabs
```css
/* path: chrome/config.css */
:root {
  --tf-display-horizontal-tabs: inline-flex;
  --tf-display-window-controls: flex;
}
```

#### Rounded borders
```css
/* path: chrome/config.css */
:root {
  --tf-rounding: 4px;
}
```

#### Align bookmarks to the left
```css
/* path: chrome/config.css */
:root {
  --tf-bookmarks-alignment: left;
}
```

#### Adjust title margins

The titles (e.g. "tabs", "navbar", "main") are `::before` pseudo-elements positioned on the border of each container. Override the margin per selector to reposition them.

```css
/* path: chrome/config.css */
/* These are just the default values, change them to fit your needs */

/* main title */
#tabbrowser-tabbox::before {
  margin: -1.75rem 0rem !important;
}

/* navbar title */
#nav-bar::before {
  margin: -16px 8px !important;
}

/* bookmarks title */
#PersonalToolbar::before {
  margin: -1.25rem 0.4rem !important;
}

/* tools title */
.buttons-wrapper::before {
  margin: -0.85rem 0.85rem !important;
}

/* tool title */
#sidebar-box::before {
  margin: -0.85rem 0.85rem !important;
}

/* vertical tabs title */
box#vertical-tabs::before {
  margin: -1.75rem .4rem !important;
}

/* horizontal tabs title */
#TabsToolbar::before {
  margin: -1rem .75rem !important;
}

/* findbar title */
findbar::before {
  margin: -1.75rem .75rem !important;
}

/* split view panel title */
.split-view-panel::before {
  margin: -1.75rem 0rem !important;
}
```

#### Do you have a banger recipe?
Feel free to open a PR and add it here!

## Tooling

The repo ships a small toolkit under `tools/firefox-chrome/` (also
symlinked into `.claude/skills/` so AI agents pick it up automatically). It
exists to solve the hardest part of maintaining a userChrome theme: Firefox's
internal UI is real DOM with its own CSS, and the selectors/IDs change between
versions — the number one cause of theme breakage.

These scripts are plain shell/Python and work on their own, no agent required.

### `sf-search.sh` — find real selectors in the latest Firefox

Searches the latest Firefox release source (via searchfox) so you can confirm a
selector actually exists before writing CSS against it.

```sh
# Where is .urlbar-background styled?
sh tools/firefox-chrome/sf-search.sh "urlbar-background" "*.css"

# Find an element in the browser DOM
sh tools/firefox-chrome/sf-search.sh "nav-bar" "*.xhtml"
```

Output is `path:line: matched line`. Zero matches for a selector textfox already
uses is a strong hint that Firefox renamed or removed it.

### `firefox-live.sh` — inspect the live browser UI

Launches a throwaway Firefox (with textfox applied) and inspects the actual
rendered chrome DOM, then cleans up after itself. Handy on its own to identify
an element's real id/classes, its runtime state attributes (`[open]`,
`[focused]`, …), and the computed styles that won the cascade.

```sh
# Inspect the nav bar
sh tools/firefox-chrome/firefox-live.sh nav-bar

# A specific selector + the computed properties you care about
sh tools/firefox-chrome/firefox-live.sh --selector "#urlbar .urlbar-background" \
   -- --computed background-color,border,box-shadow

# Bare Firefox, without textfox applied
sh tools/firefox-chrome/firefox-live.sh --vanilla nav-bar
```

> [!NOTE]
> Requires `python3` and a Firefox install. The first run creates a small
> virtualenv at `~/.cache/textfox-firefox-live/venv` for `marionette_driver`.
> Live inspection needs a display; on headless Linux prefix the command with
> `xvfb-run -a`.

### Test the Waterfox interface

Run `python3 -B tests/check.py` from a checkout with the [check prerequisites](MAINTENANCE.md#contributor-checks)
to check movement decisions, tree guides, Sine metadata and CSS/Nix options
without a browser. The Home Manager build also compares the generated variables
with the public defaults after enabling optional settings.

The full Python suite checks a legacy configuration and fresh horizontal and vertical sessions. Its checks live in
`tests/waterfox/`, grouped by appearance, layout, Sine, pinned tabs, moves and
trees. Keep the order of script loading and cleanup when adding scenarios.

#### Browser integration contracts

Each Sine script loads independently. On a Waterfox upgrade, check these
interfaces in a disposable profile before changing a native command.

| Feature | Waterfox dependencies | Behavior if missing |
| --- | --- | --- |
| Tree drops | `TreeTabsDnD.getAttachTarget`, `_placementBetween`, `_isEnabled`, `_getLogicalTab`, `_isDropIntoPinnedArea`, `_previewDropPlacement`, `_dropElementContainsAnyTab`, tree traversal and depth checks | Keep the native tree handlers |
| Drag preview | `tabDragAndDrop._updateTabStylesOnDrag`, `_animateTabMove`, `_maxTabsPerRow`, `TreeTabsDnD._getMovingSet` and `_isPlacementCandidate` | Skip the unavailable centering, animation or slot adjustment |
| Sibling movement | `_isEnabled`, `_getLogicalTab`, `_syncSubtreeStripPosition`, `getParent`, `getChildren`, `getRootTabs` and `moveTabSubtree` | Delegate shortcuts to the browser |
| Make child | Logical tab, subtree synchronization, `getParent`, `getDescendants`, `_getStateForTab`, `_wouldExceedMaxDepth` and `attachTab` | Hide the parent menu |
| Tree display | `getAncestors`, `getParent`, `toggleCollapsed` and SessionStore custom tab values | Skip missing guides, disclosure handling or manual colors independently |
| Pinned icons | Private-window detection, tab progress listeners, Places favicon observers and `getMozRemoteImageURL` | Keep native icons |

#### Running the checks

See the [benchmark guide](MAINTENANCE.md#performance) for the native/CSS/script
comparison, multi-window memory runs, JSON reports and CI history.

This test uses Python 3.10 or later to load the theme in a temporary offline
Waterfox profile. It checks toolbar colors with test themes, sidebar expansion,
tree tabs, reduced motion and the status bar in fullscreen. Pass `--smoke`
to run the CI subset for tab visibility, compact layouts, toolbar colors, and
the Sine scripts' load and unload behavior.
Pull requests run this subset. Pushes to `main`, manual runs and the weekly
Monday workflow also run the full suite, including the painted favicon checks.

```powershell
python tests/waterfox-chrome.py "C:\Program Files\Waterfox\waterfox.exe"
```

### Test the Nix profile installer in Gecko

The integration test uses Python 3.10 or later and an installed Firefox or
Waterfox. It runs offline in a new temporary profile and verifies file creation,
managed upgrades and conflict handling through Gecko's native file APIs.

```powershell
python tests/nix-profile-gecko.py "C:\Program Files\Waterfox\waterfox.exe"
```

Use the path to your browser executable. Testing the NixOS package and its
startup configuration requires running the wrapped Firefox on NixOS.

## Community

Join [#textfox:matrix.org](https://matrix.to/#/#textfox:matrix.org) for support and discussion.

## Acknowledgements

[Naezr](https://github.com/Naezr) - Icon logic and some sidebery logic.
