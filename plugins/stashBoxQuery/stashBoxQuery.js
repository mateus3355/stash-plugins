(function () {
  "use strict";

  const { React, patch, libraries } = window.PluginApi;
  const { Button, Nav } = libraries.Bootstrap;
  const { faDatabase } = libraries.FontAwesomeSolid;

  // Respect <base href> so the link works when Stash is served under a sub-path.
  const BASE_URL = document.querySelector("base")?.getAttribute("href") ?? "/";
  const TOOL_URL = `${BASE_URL}plugin/stashBoxQuery/assets/stashdb-query-tool.html`;

  // Toolbar button (next to Stats/Settings/Help) that opens the query tool in a new tab.
  function ToolButton() {
    // Read core components at render time; they may not be registered at load time.
    const { Icon } = window.PluginApi.components;
    return React.createElement(
      Nav.Link,
      {
        className: "nav-utility",
        href: TOOL_URL,
        target: "_blank",
        rel: "noopener noreferrer",
      },
      React.createElement(
        Button,
        {
          className: "minimal d-flex align-items-center h-100",
          title: "StashDB Query Tool",
        },
        React.createElement(Icon, { icon: faDatabase })
      )
    );
  }

  patch.before("MainNavBar.UtilityItems", function (props) {
    return [
      {
        children: React.createElement(
          React.Fragment,
          null,
          props.children,
          React.createElement(ToolButton)
        ),
      },
    ];
  });
})();
