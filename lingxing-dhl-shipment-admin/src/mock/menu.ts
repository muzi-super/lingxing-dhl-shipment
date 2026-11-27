/**
 * 模拟后端返回的菜单数据（树形结构）。
 * 后续接入真实接口后，用接口返回值替换此文件即可，
 * 路由（router/index.ts）和左侧菜单（MenuTree.vue）都是消费这份数据。
 *
 * 字段说明：
 * - id / parentId：菜单唯一标识及父级标识
 * - path：路由路径（一级菜单为绝对路径，子菜单为相对路径）
 * - redirect：目录节点点击后重定向到的地址
 * - component：页面组件在 src/views/ 下的相对路径（不带 .vue 后缀），
 *              由 router/index.ts 中的 resolve() 解析成真实组件
 * - meta：菜单展示信息（标题、图标）
 * - children：子菜单
 */
export const mockMenus = [
    {
        id: 1, parentId: 0, name: 'Shipment', path: '/shipment',
        redirect: '/shipment/orders',
        meta: {title: '发货管理', icon: 'Message'},
        children: [
            {
                id: 11, parentId: 1, name: 'OrderList', path: 'orders',
                component: 'order_page/OrderList', meta: {title: '订单列表', icon: 'Document'}
            },
            {
                id: 12, parentId: 1, name: 'LabelPrint', path: 'labels',
                component: 'labels_print/LabelsPrint', meta: {title: '面单打印', icon: 'Printer'}
            },
        ],
    },
    // 情况：无子菜单
    {
        id: 1, parentId: 0, name: 'Test', path: '/test',
        redirect: '/test',
        meta: {title: '测试无子集', icon: 'Message'},
        children: [],
    },
    // 情况一：多级菜单 —— 继续嵌套 children 即可，层数不限。
    // 注意：每一级"目录节点"都要配 redirect，指向它下面第一个真实页面
    {
        id: 2, parentId: 0, name: 'System', path: '/system',
        redirect: '/system/user/list',
        meta: {title: '系统管理', icon: 'Tools'},
        children: [
            {
                id: 21, parentId: 2, name: 'UserManage', path: 'user',
                redirect: '/system/user/list',
                meta: {title: '用户管理', icon: 'User'},
                children: [
                    {
                        id: 211, parentId: 21, name: 'UserList', path: 'list',
                        component: 'system/user/UserList', meta: {title: '用户列表', icon: 'List'}
                    },
                    {
                        id: 212, parentId: 21, name: 'UserLists', path: 'lists',
                        component: 'system/user/UserLists', meta: {title: '用户列表s', icon: 'List'}
                    },
                ],
            },
            {
                id: 21, parentId: 2, name: 'UserManages', path: 'users',
                redirect: '/system/users',
                meta: {title: '用户名称', icon: 'User'},
                children: [],
            },
        ],
    },
    // 情况二：只有一个二级菜单（如"设置"）—— 数据写法没有区别
    {
        id: 3, parentId: 0, name: 'Settings', path: '/settings',
        redirect: '/settings/profile',
        meta: {title: '设置', icon: 'Setting'},
        children: [
            {
                id: 31, parentId: 3, name: 'Profile', path: 'profile',
                component: 'settings/Profile', meta: {title: '个人中心', icon: 'UserFilled'}
            },
        ],
    },
]
